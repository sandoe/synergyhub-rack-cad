#!/usr/bin/env python3
"""
Export SynergyHub 27U FreeCAD Assembly to glTF 2.0 (.glb) + Standalone Three.js Viewer.

Outputs inside rack-cad/viewer/:
  - synergyhub_27u_rack.glb        (glTF 2.0 binary 3D model, meters, Y-up)
  - synergyhub_rack_viewer.html    (standalone interactive Three.js web viewer)

Run inside the kugleramme-freecad Docker container:
  docker run --rm -v /home/aso/Dokumenter/github/SynergyHub/rack-cad:/work \
    kugleramme-freecad:latest sh -c \
    "python3 /work/export_threejs_viewer.py && chown -R $(id -u):$(id -g) /work/viewer"
"""

from __future__ import annotations

import base64
import json
import math
import os
import struct
import sys
from pathlib import Path

sys.path.append("/usr/lib/freecad/lib")
sys.path.append(str(Path(__file__).resolve().parent))

import generate_rack_assembly_3d as gra

OUT_DIR = Path(__file__).resolve().parent
VIEWER_DIR = OUT_DIR / "viewer"

# Metadata shown when clicking a component in the Three.js viewer
PART_INFO = {
    "Cab_Casters": ("4× Kraftige hjul m. bremse", "Bund", "107 mm højde | Statisk last op til 1200 kg"),
    "Cab_Frame": ("Lanberg FF01-6827-12BL Kabinetramme", "27U", "600 B × 800 D × 1354 H mm (RAL 9004 sort)"),
    "Cab_Top_4Fans": ("4-blæser topmodul m. LCD-termostat", "Tag", "Medfølger i Lanberg FF01-6827-12BL"),
    "Cab_19in_Rails": ("4× Justerbare 19\" EIA-310 skinner", "U01–U27", "Front: Y=100 mm (90 mm frontplads) | Bag: Y=600 mm (500 mm afstand)"),
    "Cab_Front_Door_Frame": ("Frontdør-ramme m. lås", "Front", "Hærdet glasdør hængslet i venstre side"),
    "Cab_Front_Glass": ("Hærdet sikkerhedsglas (5 mm)", "Front", "Brug skyderen 'Åbn glasdør' til at åbne døren"),
    "U27_Patchpanel_24p": ("24-ports Patchpanel (Cat6 / Keystone)", "U27 (1U)", "482,6 × 43,65 × 100 mm"),
    "U26_Panel_C_1U": ("Panel C — 1U Montageplade (2,0 mm stål)", "U26 (1U)", "Custom lasercut/bukket plade (145 mm dyb hylde)"),
    "U26_UniFi_UCG_Fiber": ("Ubiquiti UniFi Cloud Gateway Fiber", "U26 (1U)", "212,8 × 127,6 × 30,0 mm | På 6 mm gummifødder lige under patchpanel"),
    "U25_UniFi_USW_24_PoE": ("Ubiquiti UniFi USW-24-PoE Switch", "U25 (1U)", "442,4 × 200 × 43,7 mm | Lige under UniFi UCG-Fiber"),
    "U24_CableManager_AK1202": ("Kabelstyring (Lanberg AK-1202-B)", "U24 (1U)", "1U kabelstyringspanel med 5 bøjler mellem IT og OT"),
    "U22_Panel_A_2U": ("Panel A — 2U Montageplade (2,0 mm stål)", "U22–U23 (2U)", "Custom 2U frontplade + 185 mm hylde (FG-30G + FS-108F + 2× RPi 5)"),
    "U22_FortiGate_30G": ("Fortinet FortiGate 30G (AAMS-FGT-30F)", "U22–U23", "142 × 160 × 40,5 mm | Central OT-firewall"),
    "U22_FortiSwitch_108F": ("Fortinet FortiSwitch 108F (non-PoE)", "U22–U23", "180 × 120 × 30,0 mm | 8-ports proces-switch"),
    "U22_RPi5_Tailscale": ("Raspberry Pi 5 — Tailscale Subnet Router", "U22–U23", "56 × 85 × 23 mm | På 7 mm M2.5 afstandsstykker"),
    "U22_RPi5_Spare": ("Raspberry Pi 5 — Reserve / Service (#2 øverst)", "U22–U23", "56 × 85 × 23 mm | Stablet direkte over RPi #1 fortil m. 36 mm afstandsstykker"),
    "U21_FortiSwitch_124F": ("Fortinet FortiSwitch 124F (24p PoE)", "U21 (1U)", "250 × 209 × 44 mm | Lige under FortiGate/FS-108F"),
    "U20_BrushPanel_AK1101": ("Børstepanel (Lanberg AK-1101-B)", "U20 (1U)", "Kabelføring mellem FortiSwitch 124F og Panel B"),
    "U19_Vented_Blank_1U": ("1U Ventileret blindplade (AK-1411-B)", "U19 (1U)", "Luftspalte over PLANET-switchens køleprofil"),
    "U15_Panel_B_4U_DIN": ("Panel B — 4U Tilbagetrukket DIN-kanal", "U15–U18 (4U)", "130 mm tilbagetrukket U-kanal i 2,0 mm DC01 stål"),
    "U15_DIN_Rail_420mm": ("EN 60715 TH35-7,5 DIN-skinne (420 mm)", "U15–U18", "Monteret med M5 bolte @ 25 mm deling"),
    "U15_PLANET_IGS5225": ("PLANET IGS-5225-8T2S2X (Lodret)", "U15–U18", "86 × 107,3 × 152 mm | Lodret skorstenskøling + 15,2 mm frontmargin"),
    "U15_Beckhoff_24V_PSU": ("Beckhoff 24V DC DIN-Strømforsyning", "U15–U18", "55 × 115 × 125 mm | På DIN-skinne"),
    "U15_Teltonika_NTP001": ("Teltonika NTP001 Stratum 1 GNSS Tidsserver", "U15–U18", "85 × 95 × 105 mm | Lokal NTP til OT-zoner"),
    "U14_Vented_Blank_1U": ("1U Ventileret blindplade (AK-1411-B)", "U14 (1U)", "Luftspalte under PLANET-switchen"),
    "U13_Panel_D_1U": ("Panel D — 1U Data Diode Montageplade (2,0 mm stål)", "U13 (1U)", "Custom 1U frontplade + 145 mm dyb hylde (erstatter AK-1005-B hylde)"),
    "U13_DataDiode_RPi_TX": ("Data Diode — RPi 5 Sender (TX)", "U13 (1U)", "56 × 85 × 23 mm | På 7 mm M2.5 afstandsstykker (venstre)"),
    "U13_DataDiode_MC210_A": ("Data Diode — TP-Link MC210CS A (Sender)", "U13 (1U)", "94,5 × 73 × 27 mm | 7 mm fødder + strips-slidser"),
    "U13_DataDiode_MC210_B": ("Data Diode — TP-Link MC210CS B (Modtager)", "U13 (1U)", "94,5 × 73 × 27 mm | 7 mm fødder + strips-slidser"),
    "U13_DataDiode_RPi_RX": ("Data Diode — RPi 5 Modtager (RX)", "U13 (1U)", "56 × 85 × 23 mm | På 7 mm M2.5 afstandsstykker (højre)"),
    "U13_DataDiode_Splitter": ("1×2 PLC Fiber Splitter (SC/UPC)", "U13 (1U)", "60 × 45 × 16 mm | Fastgjort bag center på Panel D"),
    "U12_Vented_Blank_1U": ("1U Ventileret blindplade (AK-1411-B)", "U12 (1U)", "Luftspalte over Dewesoft-måleserver"),
    "U03_Shelf_Dewesoft": ("4-punkts Hylde (Lanberg AK-1005-B)", "U03–U11 (9U)", "445 × 500 mm | Maks 25 kg samlet last"),
    "U03_Dewesoft_Server_350H_400D": ("Dewesoft Måleserver (350 H × 400 D)", "U03–U11 (9U)", "230 × 400 × 350 mm (< 25 kg) | Nu 48,0 mm fri højde til U12"),
    "U03_Dewesoft_MSwitch": ("Dewesoft M-Switch", "U03–U11", "150 × 110 × 35 mm | DAQ-netværk"),
    "U03_Dewesoft_XHS_1": ("Dewesoft SIRIUS XHS #1", "U03–U11", "165 × 220 × 68 mm | Højfrekvent DAQ"),
    "U03_Dewesoft_XHS_2": ("Dewesoft SIRIUS XHS #2", "U03–U11", "165 × 220 × 68 mm | Stablet over XHS #1"),
    "U02_Rear_PDU_1": ("Bagmonteret Strømskinne #1 (PDU-07F-0200-BK)", "U02 (Bag)", "7× Schuko Type F + rød afbryder | 185 mm bagrum til bagdør"),
    "U01_Rear_PDU_2": ("Bagmonteret Strømskinne #2 (PDU-07F-0200-BK)", "U01 (Bag)", "7× Schuko Type F + rød afbryder | 185 mm bagrum til bagdør"),
    "Detail_Panels_Dark": ("Patchpanel 24× RJ45, børste & ventilationsslidser", "U12–U27", "24× Cat6 Keystone porte på U27 + ventilationsslidser i blindplader"),
    "Detail_Panels_Metal": ("Keystone-rammer & D-bøjler (AK-1202-B)", "U24 & U27", "5× front-kabelføringsbøjler (U24) + 24× RJ45-metalrammer (U27)"),
    "Detail_Net_Dark": ("Ethernet RJ45, USB & SFP+ porte (IT/OT)", "U15–U26", "UniFi UCG/USW-24, FG-30G, FS-108F/124F, PLANET"),
    "Detail_Net_Metal": ("RJ45/SFP+ metalrammer & SMA (IT/OT)", "U15–U26", "Skærmede GbE/10G SFP+ bure og SMA GNSS-antennebøsning"),
    "Detail_Net_LED": ("Status- & Link-LED'er (IT/OT)", "U15–U26", "Aktiv link/aktivitet og 24V DC OK indikatorer"),
    "Detail_Net_Fiber": ("Fiber SFP/SFP+ transceivere", "U15–U26", "Optiske 10G/1G SFP+ moduler i UniFi, FortiSwitch og PLANET"),
    "Detail_Net_LCM": ("UniFi LCM Statusskærme", "U25–U26", "0,96\" og 1,3\" touch-displays på UCG-Fiber & USW-24-PoE"),
    "Detail_Diode_Dark": ("Data Diode porte (RJ45, USB & SC fiber)", "U13 (1U)", "2× RPi 5 (RJ45+USB) + 2× MC210CS optiske SC/UPC og GbE porte"),
    "Detail_Diode_Metal": ("Data Diode RJ45 & USB skærme", "U13 (1U)", "Skærmede RJ45/USB-stik på Panel D"),
    "Detail_Diode_LED": ("Data Diode Status-LED'er", "U13 (1U)", "TX/RX link- og fiber-indikatorer på MC210CS & RPi 5"),
    "Detail_Diode_Fiber": ("SC/UPC Duplex Fiber-bøsninger", "U13 (1U)", "Ensrettet optisk forbindelse mellem MC210CS A og B"),
    "Detail_Dewesoft_Dark": ("Dewesoft køleribber, USB & DAQ-bøsninger", "U03–U11", "Frontluftindtag + M-Switch RJ45 + SIRIUS XHS bøsninger"),
    "Detail_Dewesoft_Metal": ("Dewesoft DAQ-stik & RJ45-rammer", "U03–U11", "16× runde SIRIUS XHS målebøsninger + M-Switch porte"),
    "Detail_Dewesoft_LED": ("Dewesoft Power & Sync LED'er", "U03–U11", "Tænd/sync-indikatorer på server, M-Switch og XHS"),
    "Detail_PDU_Dark": ("2×7 Schuko Type F udtag", "U01–U02 (Bag)", "14× jordede 230V udtag på bagmonterede PDU'er"),
    "Detail_PDU_Metal": ("Schuko jordbøjler (Type F)", "U01–U02 (Bag)", "Sidejording i hver Schuko-brønd"),
    "Detail_PDU_Red": ("Belyst rød hovedafbryder (2× PDU)", "U01–U02 (Bag)", "Afbryder på begge Lanberg PDU-07F-0200-BK"),
}


def fc_to_gltf_pt(x_fc: float, y_fc: float, z_fc: float, pivot_gl=(0.0, 0.0, 0.0)):
    """Proper right-handed transform: FreeCAD Z-up (mm) -> glTF Y-up (meters)."""
    xg = (x_fc - 300.0) / 1000.0 - pivot_gl[0]
    yg = z_fc / 1000.0 - pivot_gl[1]
    zg = (400.0 - y_fc) / 1000.0 - pivot_gl[2]
    return (xg, yg, zg)


def tessellate_flat_mesh(shape, tol: float, pivot_gl=(0.0, 0.0, 0.0)):
    """Tessellate FreeCAD solid into flat-shaded glTF position/normal/index byte arrays."""
    pts, tris = shape.tessellate(tol)
    pos_bytes = bytearray()
    nrm_bytes = bytearray()
    idx_bytes = bytearray()

    vmin = [float("inf"), float("inf"), float("inf")]
    vmax = [float("-inf"), float("-inf"), float("-inf")]

    v_count = 0
    for i0, i1, i2 in tris:
        p0 = fc_to_gltf_pt(pts[i0].x, pts[i0].y, pts[i0].z, pivot_gl)
        p1 = fc_to_gltf_pt(pts[i1].x, pts[i1].y, pts[i1].z, pivot_gl)
        p2 = fc_to_gltf_pt(pts[i2].x, pts[i2].y, pts[i2].z, pivot_gl)

        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen < 1e-12:
            continue
        nx, ny, nz = nx / nlen, ny / nlen, nz / nlen

        for p in (p0, p1, p2):
            pos_bytes += struct.pack("<3f", p[0], p[1], p[2])
            nrm_bytes += struct.pack("<3f", nx, ny, nz)
            for k in range(3):
                if p[k] < vmin[k]:
                    vmin[k] = p[k]
                if p[k] > vmax[k]:
                    vmax[k] = p[k]
        idx_bytes += struct.pack("<3I", v_count, v_count + 1, v_count + 2)
        v_count += 3

    return bytes(pos_bytes), bytes(nrm_bytes), bytes(idx_bytes), v_count, vmin, vmax


def build_glb(all_objs) -> bytes:
    """Pack all 39 FreeCAD solids into a valid glTF 2.0 binary (.glb)."""
    bin_data = bytearray()
    buffer_views = []
    accessors = []
    materials = []
    meshes = []
    nodes = []

    # Hinged pivot for front door (left hinge at X_fc = 15 mm, Y_fc = 8 mm)
    door_pivot_gl = ((15.0 - 300.0) / 1000.0, 0.0, (400.0 - 8.0) / 1000.0)
    door_child_indices = []
    root_child_indices = []

    def append_buffer(raw: bytes, target: int) -> int:
        while len(bin_data) % 4 != 0:
            bin_data.append(0)
        offset = len(bin_data)
        bin_data.extend(raw)
        bv_idx = len(buffer_views)
        buffer_views.append({
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
            "target": target,
        })
        return bv_idx

    for name, shape, rgb, alpha in all_objs:
        is_door = name in ("Cab_Front_Door_Frame", "Cab_Front_Glass")
        pivot = door_pivot_gl if is_door else (0.0, 0.0, 0.0)
        tol = 1.0 if any(t in name for t in ("Panel_A", "Panel_B", "Panel_C", "Panel_D", "Shelf")) else (1.5 if name.startswith("Detail_") else 2.5)

        pos_b, nrm_b, idx_b, v_cnt, vmin, vmax = tessellate_flat_mesh(shape, tol, pivot)

        bv_pos = append_buffer(pos_b, 34962)  # ARRAY_BUFFER
        bv_nrm = append_buffer(nrm_b, 34962)
        bv_idx = append_buffer(idx_b, 34963)  # ELEMENT_ARRAY_BUFFER

        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos, "componentType": 5126, "count": v_cnt,
            "type": "VEC3", "min": vmin, "max": vmax,
        })
        acc_nrm = len(accessors)
        accessors.append({
            "bufferView": bv_nrm, "componentType": 5126, "count": v_cnt, "type": "VEC3",
        })
        acc_idx = len(accessors)
        accessors.append({
            "bufferView": bv_idx, "componentType": 5125, "count": v_cnt, "type": "SCALAR",
        })

        mat_idx = len(materials)
        is_metal = any(t in name for t in ("Cab_Frame", "Cab_19in", "Panel_", "Shelf", "DIN_Rail", "_Metal"))
        mat = {
            "name": f"mat_{name}",
            "pbrMetallicRoughness": {
                "baseColorFactor": [float(rgb[0]), float(rgb[1]), float(rgb[2]), float(alpha)],
                "metallicFactor": 0.85 if "_Metal" in name else (0.55 if is_metal else 0.18),
                "roughnessFactor": 0.12 if alpha < 0.5 else (0.25 if "_Metal" in name else (0.42 if is_metal else 0.58)),
            },
        }
        if name.endswith("_LED"):
            mat["emissiveFactor"] = [0.12, 0.92, 0.35]
        elif name.endswith("_Red"):
            mat["emissiveFactor"] = [0.85, 0.12, 0.12]
        elif name.endswith("_LCM"):
            mat["emissiveFactor"] = [0.05, 0.35, 0.55]
        if alpha < 0.99:
            mat["alphaMode"] = "BLEND"
            mat["doubleSided"] = True
        materials.append(mat)

        mesh_idx = len(meshes)
        meshes.append({
            "name": name,
            "primitives": [{
                "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm},
                "indices": acc_idx,
                "material": mat_idx,
            }],
        })

        node_idx = len(nodes)
        meta = PART_INFO.get(name, (name, "–", ""))
        node = {
            "name": name,
            "mesh": mesh_idx,
            "extras": {"title": meta[0], "u": meta[1], "details": meta[2]},
        }
        nodes.append(node)
        if is_door:
            door_child_indices.append(node_idx)
        else:
            root_child_indices.append(node_idx)

    # Parent door pivot node so door swings cleanly around its left hinge
    door_pivot_idx = len(nodes)
    nodes.append({
        "name": "Cab_Front_Door_Pivot",
        "translation": list(door_pivot_gl),
        "children": door_child_indices,
    })
    root_child_indices.append(door_pivot_idx)

    while len(bin_data) % 4 != 0:
        bin_data.append(0)

    gltf = {
        "asset": {"version": "2.0", "generator": "SynergyHub FreeCAD-to-glTF Exporter"},
        "scene": 0,
        "scenes": [{"name": "SynergyHub_27U_Rack", "nodes": root_child_indices}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_data)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    header = struct.pack("<3I", 0x46546C67, 2, total_len)  # glTF, v2, length
    json_hdr = struct.pack("<2I", len(json_bytes), 0x4E4F534A)  # JSON
    bin_hdr = struct.pack("<2I", len(bin_data), 0x004E4942)     # BIN
    return header + json_hdr + json_bytes + bin_hdr + bytes(bin_data)


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="da">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SynergyHub 27U Rack — Interaktiv Three.js 3D Viewer</title>
  <style>
    :root {
      --bg: #0f172a;
      --panel: rgba(15, 23, 42, 0.90);
      --border: rgba(148, 163, 184, 0.22);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); overflow: hidden; }
    #canvas-wrap { position: fixed; inset: 0; }
    #sidebar {
      position: fixed; top: 14px; left: 14px; width: 310px; max-height: calc(100vh - 28px);
      overflow-y: auto; background: var(--panel); backdrop-filter: blur(10px);
      border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px;
      box-shadow: 0 18px 40px rgba(0,0,0,0.45); z-index: 10;
    }
    h1 { font-size: 15px; font-weight: 700; margin-bottom: 3px; color: #fff; }
    .sub { font-size: 11.5px; color: var(--muted); margin-bottom: 12px; }
    .sec { border-top: 1px solid var(--border); padding-top: 10px; margin-top: 10px; }
    .sec-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; color: var(--accent); margin-bottom: 7px; }
    .btn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
    button {
      background: rgba(51, 65, 85, 0.65); color: var(--text); border: 1px solid var(--border);
      border-radius: 7px; padding: 6px 8px; font-size: 11.5px; cursor: pointer; transition: .15s;
    }
    button:hover { background: rgba(56, 189, 248, 0.22); border-color: var(--accent); }
    .slider-row { margin-bottom: 8px; }
    .slider-row label { display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 3px; }
    input[type=range] { width: 100%; accent-color: var(--accent); }
    .chk { display: flex; align-items: center; gap: 7px; font-size: 12px; margin-bottom: 5px; cursor: pointer; }
    #inspector {
      position: fixed; bottom: 14px; right: 14px; width: 330px; background: var(--panel);
      backdrop-filter: blur(10px); border: 1px solid var(--border); border-radius: 12px;
      padding: 12px 15px; z-index: 10; box-shadow: 0 12px 32px rgba(0,0,0,0.4);
    }
    #inspector .u-badge {
      display: inline-block; background: rgba(56, 189, 248, 0.2); color: var(--accent);
      border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 5px; padding: 1px 7px;
      font-size: 11px; font-weight: 700; margin-bottom: 5px;
    }
    #inspector h2 { font-size: 13.5px; margin-bottom: 3px; }
    #inspector p { font-size: 12px; color: var(--muted); line-height: 1.4; }
    #hint { position: fixed; top: 14px; right: 14px; font-size: 11.5px; color: var(--muted); background: var(--panel); padding: 7px 11px; border-radius: 8px; border: 1px solid var(--border); }
  </style>
  <script type="importmap">
    {
      "imports": {
        "three": "https://esm.sh/three@0.169.0",
        "three/addons/": "https://esm.sh/three@0.169.0/examples/jsm/"
      }
    }
  </script>
</head>
<body>
  <div id="canvas-wrap"></div>
  <div id="hint">Venstre mus: Rotér · Højre mus: Panorér · Scroll: Zoom · Klik på udstyr for info</div>

  <div id="sidebar">
    <h1>SynergyHub 27U Rack (3D)</h1>
    <div class="sub">Lanberg FF01-6827-12BL · 600×800×1461 mm · Detaljeret FreeCAD 3D-model m. RJ45/SFP/Schuko-porte</div>

    <div class="sec">
      <div class="sec-title">Kameravinkler</div>
      <div class="btn-grid">
        <button onclick="setCam('iso')">Isometrisk</button>
        <button onclick="setCam('front')">Front</button>
        <button onclick="setCam('rear')">Bagside</button>
        <button onclick="setCam('panels')">Zoom Plader A/B/C</button>
        <button onclick="setCam('dewesoft')">Zoom Dewesoft</button>
        <button onclick="setCam('top')">Oppefra</button>
      </div>
    </div>

    <div class="sec">
      <div class="sec-title">Animation & Inspektionsværktøj</div>
      <div class="slider-row">
        <label><span>Åbn glasdør</span><span id="door-val">35°</span></label>
        <input id="door-slider" type="range" min="0" max="120" value="35" />
      </div>
      <div class="slider-row">
        <label><span>Eksploderet visning</span><span id="exp-val">0 mm</span></label>
        <input id="exp-slider" type="range" min="0" max="350" value="0" />
      </div>
    </div>

    <div class="sec">
      <div class="sec-title">Vis / Skjul Lag</div>
      <label class="chk"><input type="checkbox" checked data-grp="frame" /> Kabinetramme & hjul</label>
      <label class="chk"><input type="checkbox" checked data-grp="door" /> Glasdør</label>
      <label class="chk"><input type="checkbox" checked data-grp="panels" /> Specialplader (Panel A/B/C)</label>
      <label class="chk"><input type="checkbox" checked data-grp="net" /> IT/OT Netværk (UniFi/Forti/PLANET)</label>
      <label class="chk"><input type="checkbox" checked data-grp="diode" /> Data Diode (U12–U13)</label>
      <label class="chk"><input type="checkbox" checked data-grp="dewesoft" /> Dewesoft + XHS (U03–U10)</label>
      <label class="chk"><input type="checkbox" checked data-grp="pdu" /> Bag-PDU'er (U01–U02)</label>
    </div>
  </div>

  <div id="inspector">
    <div class="u-badge" id="ins-u">39 gyldige solids · 0 kollisioner</div>
    <h2 id="ins-title">Klik på en komponent i skabet</h2>
    <p id="ins-desc">Træk i "Åbn glasdør" eller "Eksploderet visning" for at inspicere specialpladerne Panel A, B og C samt skinnerne ved Y=100/600 mm.</p>
  </div>

  <script type="module">
    import * as THREE from 'three';
    import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
    import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

    const GLB_BASE64 = "__GLB_BASE64__";

    const wrap = document.getElementById('canvas-wrap');
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0f172a);

    const camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.05, 30);
    camera.position.set(1.45, 1.25, 1.75);

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    wrap.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 0.74, 0);
    controls.enableDamping = true;

    // Studio lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.85));
    const dir1 = new THREE.DirectionalLight(0xffffff, 1.45);
    dir1.position.set(2.5, 3.8, 3.2);
    dir1.castShadow = true;
    scene.add(dir1);
    const dir2 = new THREE.DirectionalLight(0xbae6fd, 0.75);
    dir2.position.set(-2.5, 1.5, -2.5);
    scene.add(dir2);

    const grid = new THREE.GridHelper(4.0, 20, 0x334155, 0x1e293b);
    scene.add(grid);

    // Decode embedded GLB
    const binStr = atob(GLB_BASE64);
    const bytes = new Uint8Array(binStr.length);
    for (let i = 0; i < binStr.length; i++) bytes[i] = binStr.charCodeAt(i);

    let doorPivot = null;
    const allMeshes = [];
    const baseZMap = new Map();
    const groups = { frame: [], door: [], panels: [], net: [], diode: [], dewesoft: [], pdu: [] };

    function classifyGroup(name) {
      if (name.includes('Door') || name.includes('Glass')) return 'door';
      if (name.startsWith('Cab_')) return 'frame';
      if (name.includes('Panel_') || name.includes('DIN_Rail') || name.includes('Blank') || name.includes('Patch') || name.includes('CableManager') || name.includes('Brush')) return 'panels';
      if (name.includes('DataDiode') || name.includes('U12_Shelf')) return 'diode';
      if (name.includes('Dewesoft') || name.includes('U03_Shelf')) return 'dewesoft';
      if (name.includes('PDU')) return 'pdu';
      return 'net';
    }

    const loader = new GLTFLoader();
    loader.parse(bytes.buffer, '', (gltf) => {
      scene.add(gltf.scene);
      gltf.scene.traverse((obj) => {
        if (obj.name === 'Cab_Front_Door_Pivot') doorPivot = obj;
        if (obj.isMesh) {
          obj.castShadow = true;
          obj.receiveShadow = true;
          allMeshes.push(obj);
          baseZMap.set(obj, obj.position.z);
          groups[classifyGroup(obj.name)].push(obj);
        }
      });
      if (doorPivot) doorPivot.rotation.y = -THREE.MathUtils.degToRad(35);
    });

    // Door angle slider
    const doorSlider = document.getElementById('door-slider');
    const doorVal = document.getElementById('door-val');
    doorSlider.addEventListener('input', () => {
      const deg = Number(doorSlider.value);
      doorVal.textContent = `${deg}°`;
      if (doorPivot) doorPivot.rotation.y = -THREE.MathUtils.degToRad(deg);
    });

    // Exploded view slider (pulls front-mounted gear out along +Z, rear PDUs along -Z)
    const expSlider = document.getElementById('exp-slider');
    const expVal = document.getElementById('exp-val');
    expSlider.addEventListener('input', () => {
      const mm = Number(expSlider.value);
      expVal.textContent = `${mm} mm`;
      const d = mm / 1000.0;
      for (const m of allMeshes) {
        if (m.name.startsWith('Cab_')) continue;
        const baseZ = baseZMap.get(m) || 0;
        if (m.name.includes('PDU')) m.position.z = baseZ - d * 0.6;
        else if (m.name.includes('Panel_') || m.name.includes('Shelf') || m.name.includes('DIN_Rail') || m.name.includes('Patchpanel') || m.name.includes('CableManager') || m.name.includes('BrushPanel') || m.name.includes('Vented_Blank')) m.position.z = baseZ + d * 0.55;
        else m.position.z = baseZ + d * 1.15;
      }
    });

    // Layer toggles
    document.querySelectorAll('input[data-grp]').forEach((cb) => {
      cb.addEventListener('change', () => {
        const grp = cb.getAttribute('data-grp');
        for (const obj of groups[grp]) obj.visible = cb.checked;
        if (grp === 'door' && doorPivot) doorPivot.visible = cb.checked;
      });
    });

    // Camera presets
    window.setCam = (mode) => {
      const presets = {
        iso: [[1.45, 1.25, 1.75], [0, 0.74, 0]],
        front: [[0, 0.78, 2.05], [0, 0.78, 0]],
        rear: [[0, 0.78, -2.05], [0, 0.78, 0]],
        panels: [[0.55, 1.12, 1.15], [0, 1.00, 0.15]],
        dewesoft: [[0.75, 0.52, 1.10], [0, 0.48, 0.10]],
        top: [[0, 2.35, 0.01], [0, 0.74, 0]],
      };
      const [pos, tgt] = presets[mode];
      camera.position.set(...pos);
      controls.target.set(...tgt);
      controls.update();
    };

    // Click-to-inspect raycasting
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    let highlighted = null;
    let prevEmissive = null;

    window.addEventListener('pointerdown', (ev) => {
      if (ev.target !== renderer.domElement) return;
      pointer.x = (ev.clientX / window.innerWidth) * 2 - 1;
      pointer.y = -(ev.clientY / window.innerHeight) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(allMeshes.filter(m => m.visible), false);
      if (highlighted && highlighted.material && prevEmissive) {
        highlighted.material.emissive.copy(prevEmissive);
      }
      highlighted = null;
      if (hits.length > 0) {
        const hit = hits[0].object;
        highlighted = hit;
        if (hit.material && hit.material.emissive) {
          prevEmissive = hit.material.emissive.clone();
          hit.material.emissive.setHex(0x1d4ed8);
        }
        const ex = hit.userData || {};
        document.getElementById('ins-u').textContent = ex.u || hit.name;
        document.getElementById('ins-title').textContent = ex.title || hit.name;
        document.getElementById('ins-desc').textContent = ex.details || '';
      }
    });

    window.addEventListener('resize', () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    });

    function animate() {
      requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    }
    animate();
  </script>
</body>
</html>
"""


def main():
    os.chdir(OUT_DIR)
    VIEWER_DIR.mkdir(parents=True, exist_ok=True)
    print("=== SynergyHub glTF 2.0 & Three.js Exporter ===")
    gra.verify_rack_plan()
    all_objs = gra.build_cabinet_objects() + gra.build_equipment_objects()
    gra.verify_3d_solid_collisions(all_objs)

    glb_bytes = build_glb(all_objs)
    glb_path = VIEWER_DIR / "synergyhub_27u_rack.glb"
    glb_path.write_bytes(glb_bytes)
    print(f"[glTF] Wrote {glb_path.name} ({len(glb_bytes) / 1024:.1f} KB)")

    b64 = base64.b64encode(glb_bytes).decode("ascii")
    html_text = HTML_TEMPLATE.replace("__GLB_BASE64__", b64)
    html_path = VIEWER_DIR / "synergyhub_rack_viewer.html"
    html_path.write_text(html_text, encoding="utf-8")
    print(f"[Three.js] Wrote {html_path.name} ({len(html_text) / 1024:.1f} KB)")
    print("=== Done ===")


if __name__ == "__main__":
    main()
