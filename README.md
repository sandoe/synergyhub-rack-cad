# SynergyHub — 19-tommer 27U rack, CAD og 3D-print

Byg videre på SynergyHubs rack til IT- og OT-udstyr. Projektet samler en model af **Lanberg FF01-6827-12BL, 27U, 19 tommer**, fire specialdesignede monteringsplader **Panel A/B/C/D**, printudgaver af **Panel C og D** til **Prusa MK4 og XL** samt en interaktiv **Three.js-viewer**.

Her finder du tegninger til pladeproduktion, redigerbare FreeCAD-modeller, STEP-filer til udveksling og STL-filer, der er udformet til print uden support. Python-generatorerne gør det muligt at tilpasse modellerne til dit eget udstyr.

![Hele SynergyHub-racket i 3D](synergyhub_3d_sheet1_full_rack.png)

## Kom i gang

- **Se konstruktionen:** Hent projektet og åbn [3D-vieweren](viewer/synergyhub_rack_viewer.html) i en moderne browser med internetadgang.
- **Bestil metalplader:** Brug PDF-tegningerne og DXF-filerne i tabellen nedenfor; aftal buk og tolerancer med værkstedet.
- **Print Panel C og D:** Hent STL-delene og følg [print- og samlevejledningen](3d-print/3dprint_panels_c_d_guide.pdf).
- **Tilpas konstruktionen:** Ret parametrene i Python-generatorerne og regenerér filerne som beskrevet nederst.

## Panel A–D: pladedele og 2D-tegninger

| Panel | Funktion | 2D-tegning (A3) | Laserskæring 1:1 | STEP | FreeCAD |
| :--- | :--- | :--- | :--- | :--- | :--- |
| A | 2U: FortiGate 30G, FortiSwitch 108F non-PoE og 2× Raspberry Pi 5 | [PDF](panel_a_2u_drawing.pdf) · [SVG](panel_a_2u_drawing.svg) · [PNG](panel_a_2u_drawing.png) | [DXF](panel_a_2u_flat_pattern.dxf) | [STEP](panel_a_2u_fortinet_rpi.step) | [FCStd](panel_a_2u_fortinet_rpi.FCStd) |
| B | 4U: tilbagetrukket DIN-skinne til PLANET-switch, 24 V PSU og Teltonika NTP001 | [PDF](panel_b_4u_drawing.pdf) · [SVG](panel_b_4u_drawing.svg) · [PNG](panel_b_4u_drawing.png) | [DXF](panel_b_4u_din_flat_pattern.dxf) | [STEP](panel_b_4u_planet_din.step) | [FCStd](panel_b_4u_planet_din.FCStd) |
| C | 1U: UniFi Cloud Gateway Fiber (UCG-Fiber) | [PDF](panel_c_1u_drawing.pdf) · [SVG](panel_c_1u_drawing.svg) · [PNG](panel_c_1u_drawing.png) | [DXF](panel_c_1u_flat_pattern.dxf) | [STEP](panel_c_1u_ucg_fiber.step) | [FCStd](panel_c_1u_ucg_fiber.FCStd) |
| D | 1U: Data Diode med 2× Raspberry Pi 5, 2× MC210CS og fibersplitter | [PDF](panel_d_1u_drawing.pdf) · [SVG](panel_d_1u_drawing.svg) · [PNG](panel_d_1u_drawing.png) | [DXF](panel_d_1u_flat_pattern.dxf) | [STEP](panel_d_1u_data_diode.step) | [FCStd](panel_d_1u_data_diode.FCStd) |

![Panel A: 2U Fortinet og Raspberry Pi](panel_a_2u_drawing.png)
![Panel B: 4U DIN-skinne](panel_b_4u_drawing.png)
![Panel C: 1U UCG-Fiber](panel_c_1u_drawing.png)
![Panel D: 1U Data Diode](panel_d_1u_drawing.png)

### Produktion og pasform

Metaludgaverne tager udgangspunkt i 2,0 mm stål, indvendig bukkeradius 2,0 mm og K-faktor 0,40. DXF-filerne er i millimeter. Bekræft materiale, bukkedata og tolerancer med værkstedet før produktion, og afgrat kanterne. Maskér jordingspunkt og DIN-skinnens kontaktflade før lakering.

Panel A har 185 mm hyldedybde; Panel C og D har 145 mm. Panel B trækker DIN-skinnen 130 mm tilbage. Kontrollér de fysiske enheders mål og revisioner: Panel A er til FortiSwitch 108F **non-PoE**. Bevar ventilation over og under Panel B. På metaludgaven af Panel C skal afstanden mellem frontudskæring og buk afklares med værkstedet.

## 3D-print: Panel C og D til Prusa MK4 / XL

Delene i [3d-print/](3d-print/) er opdelt til **MK4: 250 × 210 mm** og **XL: 360 × 360 mm**. Panel C består af tre bundsektioner og ét topstykke; Panel D består af to halvdele og to topstykker. Største del er ca. 241,3 × 145,0 × 43,65 mm. Begge printere bruger samme STL-filer.

| Panel | Del — print 1 af hver | STL til MK4 og XL | STEP |
| :--- | :--- | :--- | :--- |
| C | left | [STL](3d-print/panel_c_3dp_left.stl) | [STEP](3d-print/panel_c_3dp_left.step) |
| C | center | [STL](3d-print/panel_c_3dp_center.stl) | [STEP](3d-print/panel_c_3dp_center.step) |
| C | right | [STL](3d-print/panel_c_3dp_right.stl) | [STEP](3d-print/panel_c_3dp_right.step) |
| C | top_bar | [STL](3d-print/panel_c_3dp_top_bar.stl) | [STEP](3d-print/panel_c_3dp_top_bar.step) |
| D | left | [STL](3d-print/panel_d_3dp_left.stl) | [STEP](3d-print/panel_d_3dp_left.step) |
| D | right | [STL](3d-print/panel_d_3dp_right.stl) | [STEP](3d-print/panel_d_3dp_right.step) |
| D | top_bar_left | [STL](3d-print/panel_d_3dp_top_bar_left.stl) | [STEP](3d-print/panel_d_3dp_top_bar_left.step) |
| D | top_bar_right | [STL](3d-print/panel_d_3dp_top_bar_right.stl) | [STEP](3d-print/panel_d_3dp_top_bar_right.step) |

| Samlet model / vejledning | Filer |
| :--- | :--- |
| Panel C, samlet reference | [STEP](3d-print/panel_c_3dp_assembled.step) |
| Panel D, samlet reference | [STEP](3d-print/panel_d_3dp_assembled.step) |
| Print- og samlevejledning | [PDF](3d-print/3dprint_panels_c_d_guide.pdf) · [PNG](3d-print/3dprint_panels_c_d_guide.png) |

![Printdele og samlevejledning til Panel C og D](3d-print/3dprint_panels_c_d_guide.png)

### PrusaSlicer: projektets udgangspunkt

Brug **ASA** eller **PETG-CF**, som angivet i projektets printguide. Vælg en profil til den konkrete printer og filamentproducentens temperaturer; til ASA anvendes egnet kabinet, og til PETG-CF en slidbestandig dyse.

| Indstilling | Udgangspunkt fra printguiden |
| :--- | :--- |
| Orientering | Behold STL-filernes orientering, med bunden fladt på byggepladen |
| Support | Fra; delene er udformet til print uden support |
| Laghøjde | 0,20 mm, Structural |
| Perimetre | 4–5 |
| Infill | 35–40 %, Gyroid |

Kontrollér lagvisningen og pasformen i et prøveprint før den endelige montering. Printudgaverne har andre afstandsmål under udstyret end metalpladerne.

### Stykliste til ét printet Panel C + ét printet Panel D

| Befæstelse | Panel C | Panel D | I alt / bemærkning |
| :--- | ---: | ---: | :--- |
| M4 × 20 mm bolte | 8 | 4 | 12 til samlingsflanger |
| Store M4-skiver | 16 | 8 | 24, én på hver side af samlingen |
| M4-låsemøtrikker | 8 | 4 | 12 |
| M3 × 5,7 mm varmeindsatser | 2 | 6 | 8; boring Ø4,2 mm |
| M3 × 10 mm skruer | 2 | 6 | 8 til topstykker |
| M2,5 × 4 mm varmeindsatser | 0 | 8 | 8 til Raspberry Pi; boring Ø3,8 mm |
| M2,5 × 6 mm skruer | 0 | 8 | 8 til de to Raspberry Pi |
| Gummifødder / afstandsklodser | 2,5 mm høje under UCG-Fiber | 4,0 mm høje under MC210CS | Antal er ikke specificeret i generatorens guide |
| Rackbefæstelse | M6 | M6 | Store skiver eller stålbagplade ved rackørerne; antal tilpasses rackmonteringen |

## Laserskåret 5 mm træplade (Panel A, C og D)

Hvis 3D-print tager for lang tid, kan **Panel A (2U)**, **Panel C (1U)** og **Panel D (1U)** i stedet laserskæres i **5,0 mm birkekrydsfiner** til **limfri samling** (*indtrukne lukkede indstikshuller `2,50 mm` fra bundkant og `3,00 mm` fra sidekanter + `4× M3×16 mm` T-slids-hjørnelåse pr. panel*, 1:1 DXF med lagene `CUT` (rød) og `ENGRAVE` (grøn), forkompenseret med **`KERF = 0,10 mm`** -> `4,90 mm` slidsbredde) på under en time.

> **Sikkerhedsbemærkning:** **Panel B (4U DIN-skinne med 230V AC / 24V DC strømforsyning)** skal fortsat udføres i metalplade for elsikkerhed, brandkrav og varmeafledning og er derfor bevidst udeladt af træfilerne.

![Laserskåret 5 mm birkekrydsfiner — oversigt for Panel A, C og D](lasercut-wood-5mm/lasercut_wood_5mm_guide.png)

| Fil | Indhold | Format |
| :--- | :--- | :--- |
| [panel_a_2u_wood_5mm.dxf](lasercut-wood-5mm/panel_a_2u_wood_5mm.dxf) | Panel A (2U, 8 samlede dele inkl. `A8_RPi_Mid_Shelf` mellem de 2 RPi 5: FG-30G + FS-108F + 2× RPi 5) | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [panel_c_1u_wood_5mm.dxf](lasercut-wood-5mm/panel_c_1u_wood_5mm.dxf) | Panel C (1U, 5 dele: UCG-Fiber) | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [panel_d_1u_wood_5mm.dxf](lasercut-wood-5mm/panel_d_1u_wood_5mm.dxf) | Panel D (1U, 6 dele inkl. TX/RX-skillevæg: Data Diode) | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [kerf_test_comb_5mm.dxf](lasercut-wood-5mm/kerf_test_comb_5mm.dxf) | Kerf-testkam (4,60–5,20 mm slidsbredde + 5 mm testtap) | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [samlemanual_5mm_trae.pdf](lasercut-wood-5mm/samlemanual_5mm_trae.pdf) | Komplet trin-for-trin samlemanual (LaTeX + TikZ) | PDF · [LaTeX (.tex)](lasercut-wood-5mm/samlemanual_5mm_trae.tex) |
| [lasercut_wood_5mm_guide.pdf](lasercut-wood-5mm/lasercut_wood_5mm_guide.pdf) | A3-oversigtsark (2D laserskema & 3D samling) | PDF · [PNG](lasercut-wood-5mm/lasercut_wood_5mm_guide.png) |
| Samlede 3D STEP-modeller | [Panel A](lasercut-wood-5mm/panel_a_wood_5mm_assembled.step) · [Panel C](lasercut-wood-5mm/panel_c_wood_5mm_assembled.step) · [Panel D](lasercut-wood-5mm/panel_d_wood_5mm_assembled.step) | STEP (verificeret 0 kollisioner) |

**Monteringstips (5,0 mm):** Skær først [kerf_test_comb_5mm.dxf](lasercut-wood-5mm/kerf_test_comb_5mm.dxf) i den konkrete 5 mm plade (DXF-filerne er prækompenseret til `KERF = 0,10 mm`). Klik delene sammen i de lukkede indstikshuller, og spænd hvert panel sammen **uden lim** med 4× **M3 × 16 mm** bolte og møtrikker i T-slidserne (se [samlemanual_5mm_trae.pdf](lasercut-wood-5mm/samlemanual_5mm_trae.pdf)). Brug brede M6-karosseriskiver (Ø18–20 mm) ved rackskinnerne samt evt. bagstøtte på L-skinner under det 185 mm dybe Panel A.

### 3,0 mm birkekrydsfiner (limfri)

Kører I med **3,0 mm birkekrydsfiner**, findes det komplette sæt med identisk limfri konstruktion (`KERF = 0,10 mm` -> `2,90 mm` lukkede indstikshuller, `2,50 mm` massiv bundkant, `3,00 mm` sidekant, `4× M3×12 mm` T-slids-hjørnelåse pr. panel og originale udskæringshøjder) pakket direkte til **FLUX Beambox Pro (`600 × 375 mm`, alle ark `<= 575 × 303 mm`)** i [`lasercut-wood-3mm/`](lasercut-wood-3mm):

| Fil (3,0 mm) | Indhold | Format |
| :--- | :--- | :--- |
| [panel_a_2u_wood_3mm_ark1.dxf](lasercut-wood-3mm/panel_a_2u_wood_3mm_ark1.dxf) | Panel A — Ark 1 (`572 × 303 mm`): `A1_Faceplate_2U`, `A2_Floor`, `A8_RPi_Mid_Shelf` | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [panel_a_2u_wood_3mm_ark2.dxf](lasercut-wood-3mm/panel_a_2u_wood_3mm_ark2.dxf) | Panel A — Ark 2 (`575 × 252 mm`): `A5_Rear_Wall`, sidevægge `A3/A4`, skillevægge `A6/A7` | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [panel_c_1u_wood_3mm.dxf](lasercut-wood-3mm/panel_c_1u_wood_3mm.dxf) | Panel C (`483 × 295 mm`, 1U, 5 dele: UCG-Fiber) | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [panel_d_1u_wood_3mm.dxf](lasercut-wood-3mm/panel_d_1u_wood_3mm.dxf) | Panel D (`483 × 295 mm`, 1U, 6 dele inkl. TX/RX-skillevæg: Data Diode) | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [kerf_test_comb_3mm.dxf](lasercut-wood-3mm/kerf_test_comb_3mm.dxf) | Kerf-testkam (2,60–3,20 mm slidsbredde + 3 mm testtap) | 1:1 DXF (`CUT` / `ENGRAVE`) |
| [samlemanual_3mm_trae.pdf](lasercut-wood-3mm/samlemanual_3mm_trae.pdf) | Komplet trin-for-trin limfri samlemanual (LaTeX + TikZ) | PDF · [LaTeX (.tex)](lasercut-wood-3mm/samlemanual_3mm_trae.tex) |
| [lasercut_wood_3mm_guide.pdf](lasercut-wood-3mm/lasercut_wood_3mm_guide.pdf) | A3-oversigtsark (2D laserskema & 3D samling) | PDF · [PNG](lasercut-wood-3mm/lasercut_wood_3mm_guide.png) |
| Samlede 3D STEP-modeller | [Panel A](lasercut-wood-3mm/panel_a_wood_3mm_assembled.step) · [Panel C](lasercut-wood-3mm/panel_c_wood_3mm_assembled.step) · [Panel D](lasercut-wood-3mm/panel_d_wood_3mm_assembled.step) | STEP (verificeret 0 kollisioner) |

> **Stivhedsnote (3,0 mm):** Brug ekstra brede **M6-karosseriskiver (`Ø20–25 mm`)** ved rackskinnerne og understøt **Panel A (185 mm dyb)** bagtil med L-skinner i rackskabet, da 3,0 mm plade flekser mere end 5,0 mm krydsfiner.

## Komplet 27U-samling og interaktiv viewer

| Indhold | Filer |
| :--- | :--- |
| Komplet rackmodel | [FreeCAD](synergyhub_27u_rack_assembly.FCStd) · [STEP](synergyhub_27u_rack_assembly.step) |
| A3-ark 1: hele racket og komponentoversigt | [PDF](synergyhub_3d_sheet1_full_rack.pdf) · [PNG](synergyhub_3d_sheet1_full_rack.png) |
| A3-ark 2: detaljer af Panel A–D | [PDF](synergyhub_3d_sheet2_panels_detail.pdf) · [PNG](synergyhub_3d_sheet2_panels_detail.png) |
| A3-ark 3: nedre rack og frirum | [PDF](synergyhub_3d_sheet3_lower_rack_clearances.pdf) · [PNG](synergyhub_3d_sheet3_lower_rack_clearances.png) |
| Front-/sideoversigt og U-placeringer | [PDF](synergyhub_27u_rack_3d_views.pdf) · [PNG](synergyhub_27u_rack_3d_views.png) |
| Standalone Three.js-viewer | [HTML](viewer/synergyhub_rack_viewer.html) |
| 3D-model til andre viewers | [GLB / glTF 2.0](viewer/synergyhub_27u_rack.glb) |

Vieweren har kameravinkler, animeret glasdør, eksploderet visning, lagvalg og komponentinformation ved klik. HTML-filen indeholder modeldata, men henter Three.js-moduler fra esm.sh og kræver derfor internetadgang. GitHub viser filen som kildekode; hent projektet for at bruge vieweren lokalt.

![Detaljer af de fire monteringsplader](synergyhub_3d_sheet2_panels_detail.png)

## Parametriske generatorer og regenerering med Docker

| Python-kilde | Genererer |
| :--- | :--- |
| [generate_rack_drawings.py](generate_rack_drawings.py) | Panel A–D: DXF, A3-tegninger, FreeCAD og STEP |
| [generate_rack_assembly_3d.py](generate_rack_assembly_3d.py) | Komplet rackmodel og oversigtsark |
| [generate_detailed_3d_sheets.py](generate_detailed_3d_sheets.py) | Tre detaljerede A3-ark med 3D-visninger |
| [generate_3dprint_panels.py](generate_3dprint_panels.py) | Printdele til Panel C/D samt samlevejledning |
| [generate_lasercut_wood_5mm.py](generate_lasercut_wood_5mm.py) | Laserskåret 5 mm træplade til Panel A, C og D (DXF, STEP og A3-guide) |
| [generate_lasercut_wood_3mm.py](generate_lasercut_wood_3mm.py) | Laserskåret 3 mm træplade til Panel A, C og D (DXF, STEP og A3-guide) |
| [export_threejs_viewer.py](export_threejs_viewer.py) | GLB og standalone HTML-viewer |

Ret parametrene i kilderne og kør fra projektets rod (`./`). Kommandoen skriver de genererede filer på ny.

**Forudsætning:** Et lokalt Docker-image med navnet `kugleramme-freecad:latest`, Python 3, FreeCADs Python-moduler (`FreeCAD`, `Part`, `Import`, `Mesh`) og generatorernes øvrige afhængigheder, herunder ezdxf, svgwrite, NumPy og Matplotlib samt kommandolinjeværktøjet `rsvg-convert` (librsvg). Projektet indeholder ingen Dockerfile eller offentlig imageadresse; imaget skal være tilgængeligt eller opbygges separat. Kommandoen nedenfor er en kørselsvejledning, ikke en dokumenteret installation af imaget.

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -e MPLCONFIGDIR=/tmp/matplotlib \
  -v "$(pwd)/:/work" -w /work \
  kugleramme-freecad:latest sh -c '
    python3 ./generate_rack_drawings.py &&
    python3 ./generate_rack_assembly_3d.py &&
    python3 ./generate_detailed_3d_sheets.py &&
    python3 ./generate_3dprint_panels.py &&
    python3 ./generate_lasercut_wood_5mm.py &&
    python3 ./generate_lasercut_wood_3mm.py &&
    python3 ./export_threejs_viewer.py
  '
```

Åbn de nye CAD-filer og tegninger, gennemse printdelene i sliceren, og kontrollér fysiske mål og frirum efter ændringer. FreeCAD-backupfiler og Python-cache er udeladt fra versionsstyring via `.gitignore`.

## Bidrag og licens

Forslag, fejlrapporter og forbedringer er velkomne som issues eller pull requests. Beskriv gerne printer, materiale, udstyrsrevision og målte afvigelser, så andre kan gentage dine erfaringer. Ved geometriske ændringer bør generatoren og de tilhørende eksportfiler følges ad.

Projektet udgives under [MIT-licensen](LICENSE). Copyright (c) 2026 Aarhus Maskinmesterskole / Anders Sandø.
