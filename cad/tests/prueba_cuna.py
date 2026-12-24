import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cadquery as cq
from cuna import *
def board_parts(dy=0.0):
    P = {}
    P["board (PCB)"]   = box(XE0, XE1, 7.68+dy, 9.28+dy, -28.97, 28.23)
    P["pin plastic"] = box(XE0+0.13, XE0+2.67, 5.24+dy, 7.68+dy, -28.9, 21.9).union(
                          box(XE1-2.67, XE1-0.13, 5.24+dy, 7.68+dy, -28.9, 21.9))
    pins = None
    for xc in (XE0+1.4, XE1-1.4):
        for n in range(1, 21):
            zc = -28.9 + 1.27 + (20-n)*2.54
            p = box(xc-0.32, xc+0.32, 0.02+dy, 5.24+dy, zc-0.32, zc+0.32)
            pins = p if pins is None else pins.union(p)
    P["pins"] = pins
    P["module"]  = box(XE0+5.1, XE1-5.1, 9.28+dy, 12.38+dy, 2.73, 28.23)
    xm = (XE0+XE1)/2
    P["camera"]  = box(xm-4.5, xm+4.5, 12.38+dy, 17.07+dy, 16.0, 25.0)
    P["USB-C"]   = box(XE0+3.8, XE0+12.7, 9.28+dy, 12.48+dy, -28.97, -21.5).union(
                   box(XE1-12.7, XE1-3.8, 9.28+dy, 12.48+dy, -28.97, -21.5))
    for nm, xc in (("USB cable left", XE0+8.25), ("USB cable right", XE1-8.25)):
        P[nm] = box(xc-6, xc+6, 7.58+dy, 14.18+dy, -54, -28.98)
    def dup(xc, n):
        zc = -28.9 + 1.27 + (20-n)*2.54
        return box(xc-1.3, xc+1.3, 5.24-14+dy, 5.24+dy, zc-1.3, zc+1.3)
    d = dup(XE0+1.4, 19).union(dup(XE0+1.4, 20)).union(dup(XE1-1.4, 17)).union(dup(XE1-1.4, 20))
    P["wires GPIO14/5V/GPIO21/GND"] = d
    f = None
    for n in range(3, 10):
        q = dup(XE1-1.4, n); f = q if f is None else f.union(q)
    P["future wires GPIO1,2,42,41,40,39,38"] = f
    return P
for dy, tag in ((0.0, "board resting at the back"), (0.52, "board against the lips")):
    print("---", tag)
    for nm, s in board_parts(dy).items():
        v = cuna.intersect(s).val().Volume() if cuna.intersect(s).vals() else 0.0
        print(f"{'OK ' if v < 1e-3 else 'CLASH'} {nm:42s} {v:.3f} mm3")
s = cuna.val()
def t(name, p, expect):
    got = s.isInside(cq.Vector(*p)); print(('OK ' if got == expect else 'FAIL'), name)
print("--- points")
t("back plate under the pins", (17, -1, 20), True)
t("back plate ends (pins 15-20 clear)", (17, -1, -15), False)
t("future-wire window", (30, -1, 8), False)
t("support at pin 2, right row", (30, -1, 18.1), True)
t("support at pins 10-14, right row", (30, -1, -7), True)
t("left lip", (3.5, 10.5, 0), True)
t("lower left stop", (4.0, 6.6, -30), True)
t("horn screw hole", (1.5, 5, 0), False)
t("screwdriver access", (32.8, 5, 0), False)
t("front cable-tie slot", (1.5, 17, 4.35), False)
t("arm support between slots", (1.5, 17, 2.6), True)
t("M2 slot over the arm", (1.5, 17, 0), False)
t("rear lobe", (1.5, -11, 0), True)
t("top cable tie", (32.8, 9.4, 29.8), False)
