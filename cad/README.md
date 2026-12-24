# DUM-E CAD (CadQuery 2.8)

Parts printed in PLA (Bambu). Units in mm. Each `.py` generates its STL/STEP when run.

File names are kept in Spanish because the scripts import each other by name:
*base_pan* = pan base, *horquilla* = yoke, *cuna* = cradle, *voladizo* = cantilever,
*prueba* = test, *imprimir* = print.

| Part | Source | Print | Notes |
|---|---|---|---|
| Pan base | `base_pan.py` | `base_pan.stl` | Pan servo fixed with M2 + washer + nut. |
| Yoke v2 (tilt) | `horquilla_v2.py` | `horquilla_v2.stl` | Plate on the pan servo's horn. 30 mm arm with a 5.6 x 2.0 mm channel for the servo's flat cable (top and bottom). Print plate down on the bed, no supports, 4 walls, 40 % infill. |
| Board cradle | `cuna.py` | `cuna_imprimir.stl` | Freenove ESP32-S3 (57.2 x 28.2 mm). Tilt horn tied with 2 cable ties of 2.5 mm + center screw. |

## Virtual tests
- `tests/prueba_v2.py`: inserting the servo with its cable into the yoke (v1 clashes, v2 passes), channel margin, screw bite and point checks.
- `tests/prueba_cuna.py`: fit of the board, pins, camera, USB and Dupont wires in the cradle.

Run from `cad/`: `python3 tests/prueba_v2.py`

## Known issues
- Yoke v2: the cable channel leaves the servo's self-tapping screws no plastic to bite into. For now they are held by 2 cable ties around the arm, above the flanges. Permanent fix: M2x12 + washer + nut from behind.
- Cradle v1: the window for future wires ended up on the wrong side (mirrored); fix in v2.
- With the tilt at 90°, the board's USB-C hits the yoke's plate.

`legacy/horquilla_voladizo.py` is yoke v1 (it cracked when the cable was pushed through). It is kept because the test uses it as a control.
