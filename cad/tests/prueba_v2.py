import cadquery as cq, math
import sys, os; sys.path[:0] = [os.path.join(os.path.dirname(__file__), ".."), os.path.join(os.path.dirname(__file__), "..", "legacy")]
import horquilla_voladizo as H1, horquilla_v2 as H2
Y1, Y2 = H1.y, H2.y2
box = H2.box
def inter(a, b):
    vs = a.intersect(b).vals()
    return sum(v.Volume() for v in vs) if vs else 0.0

# ---- the kit's SG90 servo (measured by Ramces) ----
L, W   = 22.94, 12.2      # body length (Z) x width (Y)
HB     = 15.9             # flange underside -> body bottom (the part that goes through the arm)
FL, FT = 32.36, 2.5       # flange tip to tip, thickness
CW, CT = 3.6, 1.2         # flat cable: width, thickness (worst case)
RB     = 0.8              # inner bend radius where it leaves the face
E      = RB + CT          # how far the cable sticks out of the narrow face (2.0)
F = H2.ARM_FRONT; ZC = H2.POCKET_Z

def servo(s, lado, e=E, hexit=4.0):
    """s = how far the body bottom has passed the front face; lado=+1 cable up, -1 cable down"""
    xb = F - s                          # body bottom
    body = box(xb, xb+HB, -W/2, W/2, ZC-L/2, ZC+L/2)
    fl   = box(xb+HB, xb+HB+FT, -W/2, W/2, ZC-FL/2, ZC+FL/2)
    xe   = xb + hexit                   # cable exit
    zf   = ZC + lado*L/2                # narrow face on the cable side
    z0, z1 = sorted((zf, zf + lado*e))
    cab  = box(-75, xe + CT/2, -CW/2, CW/2, z0, z1)   # envelope: bend + run toward the back
    return body, fl, cab

print("=== 1) insertion: full sweep (body + flange + cable with its bend) ===")
for nm, Y in (("v1 (printed)   ", Y1), ("v2 (new)       ", Y2)):
    for lado, tag in ((1, "cable up  "), (-1, "cable down")):
        worst = 0.0; where = None
        for i in range(0, 33):
            s = -2 + i*0.5
            if s > HB - 0.02: s = HB - 0.02
            b, f, c = servo(s, lado)
            v = inter(Y, b) + inter(Y, f) + inter(Y, c)
            if v > worst: worst, where = v, s
        print(f"{nm} {tag}: {'PASS ' if worst < 1e-3 else 'CLASH'}  worst clash {worst:7.3f} mm3" + (f" (with the bottom {where:.1f} mm in)" if where is not None else ""))

print("=== 2) margin: how far the bent cable can stick out and still pass (v2) ===")
for lado in (1, -1):
    lo, hi = 1.0, 3.5
    for _ in range(18):
        m = (lo+hi)/2
        b, f, c = servo(HB/2, lado, e=m)
        (lo, hi) = (m, hi) if inter(Y2, c) < 1e-4 else (lo, m)
    print(f"  side {'up  ' if lado>0 else 'down'}: up to {lo:.2f} mm (cable 1.2 + bend 0.8 = 2.0)")

print("=== 3) final position: nothing clashes except the screws ===")
for lado in (1, -1):
    b, f, c = servo(HB, lado)
    print(f"  body {inter(Y2,b):.4f} | flange {inter(Y2,f):.4f} mm3 | cable exit at X={F-HB+4.0:.1f} (arm rear face X={H2.ARM_BACK:.1f})")
# cable running down behind the arm to the plate (axis-down orientation)
down = box(F-HB+4.0-CT/2-0.6, F-HB+4.0+CT/2, -CW/2, CW/2, H2.PLATE_T, ZC-L/2)
print(f"  cable running down behind to the plate: clash {inter(Y2, down):.4f} mm3")

print("=== 4) flange screw bite (volume of plastic the thread bites into) ===")
for cc in (28.0, 27.5):
    r = []
    for Y in (Y1, Y2):
        tot = 0
        for sz in (1, -1):
            scr = cq.Workplane("YZ").circle(1.0).extrude(5.5).translate((F-5.5, 0, ZC+sz*cc/2))
            tot += inter(Y, scr)
        r.append(tot)
    print(f"  flanges {cc} mm center to center: v1 {r[0]:.2f} mm3 | v2 {r[1]:.2f} mm3 ({100*r[1]/r[0]:.0f} %)")

print("=== 5) points ===")
s2 = Y2.val()
def t(name, p, expect):
    got = s2.isInside(cq.Vector(*p)); print(('OK   ' if got == expect else 'FAIL '), name)
t("top channel (center)", (-33, 0, 59.5), False)
t("top channel (edge)", (-33, 2.5, 60.3), False)
t("wall beside the top channel", (-33, 3.3, 59.0), True)
t("bottom channel (center)", (-33, 0, 34.5), False)
t("wall beside the bottom channel", (-33, -3.3, 35.0), True)
t("pocket", (-33, 0, 47), False)
t("side wall (was 5.75, now 8.75)", (-33, 14.5, 47), True)
t("side wall, opposite side", (-33, -14.5, 47), True)
t("outside the arm", (-33, 15.5, 47), False)
t("plastic the top screw bites into", (-33, 1.0, 61.0), True)
t("plastic the bottom screw bites into", (-33, -1.0, 33.0), True)
t("screw slot", (-33, 0, 62.5), False)
t("entrance chamfer (front face)", (-30.3, 2.0, 60.75), False)
t("no chamfer further in", (-32.5, 2.0, 60.75), True)
t("left rear gusset", (-40, 13.75, 8), True)
t("right rear gusset", (-40, -13.75, 8), True)
t("clear cable path between gussets", (-42, 0, 12), False)
t("front gusset", (-25, 0, 8), True)
for a in (0, 90, 180, 270):
    for rr in (4.6, 6.0, 10.0, 14.5):
        p = (rr*math.cos(math.radians(a)), rr*math.sin(math.radians(a)), 2.5)
        if s2.isInside(cq.Vector(*p)): print("FAIL radial slot", a, rr)
print("OK    radial slots clear from r=4.6 to 14.5 at 0/90/180/270")
t("plate between slots (45 degrees)", (7.07, 7.07, 2.5), True)
t("arm cable-tie slots", (-33, 8, 20), False)
bb = s2.BoundingBox()
print(f"=== part: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm | {s2.Volume()/1000:.1f} cm3 | solids: {len(Y2.solids().vals())} | valid: {s2.isValid()}")
