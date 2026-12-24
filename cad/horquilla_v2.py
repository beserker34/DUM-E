import cadquery as cq, math
# Tilt yoke v2 = v1 + channel for the flat cable + wider arm + rear gussets
#                    + plate slots reaching the center hole
# Frame: origin on the pan axis, X toward the cradle side, Z up (plate at Z 0..5)

# ---------- servo pocket (SAME as v1: fits the kit's MG90S and SG90) ----------
pl, pw    = 23.10, 12.50        # length (Z) x width (Y)
FLANGE_CC = 28.0
PILOT_W   = 1.7
SLOT_LEN  = 7.0
# flat-cable channel on BOTH narrow faces (cable up or down)
GW, GD    = 5.6, 2.0            # width (Y) and depth (Z)
GCH       = 1.0                 # chamfer at the channel entrances

# ---------- plate (same as v1, radial slots from r=3) ----------
PLATE_T  = 5.0
PX0, PX1 = -50.0, 20.0
PY       = 19.0
HUB_D    = 8.0
RAD_R0, RAD_R1, RAD_W = 3.0, 16.0, 2.4

# ---------- arm ----------
ARM_FRONT = -30.0
ARM_T     = 6.0
ARM_HW    = 15.0                # v1: 12.0  -> 8.75 mm side walls (v1: 5.75)
POCKET_Z  = PLATE_T + 42.0
ARM_TOP   = POCKET_Z + FLANGE_CC/2 + SLOT_LEN/2 + 3.5
ARM_BACK  = ARM_FRONT - ARM_T

G_LEN, G_H, G_HW = 11.0, 20.0, 4.0     # front gusset (unchanged)
RG_LEN, RG_H, RG_T = 10.0, 20.0, 2.5   # rear gussets, flush with the sides
ZW, ZL = 2.2, 3.5

PFLOOR = POCKET_Z - pl/2        # 35.45
PCEIL  = POCKET_Z + pl/2        # 58.55

def box(x0,x1,y0,y1,z0,z1):
    return cq.Workplane("XY").box(x1-x0,y1-y0,z1-z0,centered=False).translate((x0,y0,z0))
def tri_xz(pts, y0, y1):        # triangle in (X,Z) extruded from y0 to y1   (XZ: normal -Y)
    return cq.Workplane("XZ").polyline(pts).close().extrude(y1-y0).translate((0, y1, 0))

plate  = box(PX0,PX1,-PY,PY,0,PLATE_T).edges("|Z").fillet(6.0)
arm    = box(ARM_BACK,ARM_FRONT,-ARM_HW,ARM_HW,0,ARM_TOP).edges("|X").edges(">Z").fillet(8.0)
gusset = tri_xz([(ARM_FRONT,PLATE_T),(ARM_FRONT+G_LEN,PLATE_T),(ARM_FRONT,PLATE_T+G_H)], -G_HW, G_HW)
y = plate.union(arm).union(gusset)
for (ya, yb) in ((ARM_HW-RG_T, ARM_HW), (-ARM_HW, -ARM_HW+RG_T)):
    y = y.union(tri_xz([(ARM_BACK,PLATE_T),(ARM_BACK-RG_LEN,PLATE_T),(ARM_BACK,PLATE_T+RG_H)], ya, yb))

# through pocket
y = y.cut(box(ARM_BACK-1,ARM_FRONT+1,-pw/2,pw/2,PFLOOR,PCEIL))
# cable channels (bottom and top), through the full arm thickness
y = y.cut(box(ARM_BACK-1,ARM_FRONT+1,-GW/2,GW/2,PFLOOR-GD,PFLOOR+0.01))
y = y.cut(box(ARM_BACK-1,ARM_FRONT+1,-GW/2,GW/2,PCEIL-0.01,PCEIL+GD))
# chamfers on the 4 channel entrances (so the cable neither snags nor gets cut)
fz, cz = PFLOOR-GD, PCEIL+GD
for xe, sx in ((ARM_BACK, 1), (ARM_FRONT, -1)):
    y = y.cut(tri_xz([(xe-sx*0.1, fz-GCH-0.1), (xe-sx*0.1, fz+0.05), (xe+sx*(GCH+0.05), fz+0.05)], -GW/2, GW/2))
    y = y.cut(tri_xz([(xe-sx*0.1, cz+GCH+0.1), (xe-sx*0.1, cz-0.05), (xe+sx*(GCH+0.05), cz-0.05)], -GW/2, GW/2))
# pilot slots for the flanges
for s in (1,-1):
    y = y.cut(cq.Workplane("YZ").slot2D(SLOT_LEN,PILOT_W,90).extrude(ARM_T+4)
                .translate((ARM_BACK-2,0,POCKET_Z+s*FLANGE_CC/2)))
# mount to the pan servo's horn
y = y.cut(cq.Workplane("XY").circle(HUB_D/2).extrude(PLATE_T+2).translate((0,0,-1)))
for a in (0,90,180,270):
    r=(RAD_R0+RAD_R1)/2
    y = y.cut(cq.Workplane("XY").slot2D(RAD_R1-RAD_R0,RAD_W,a).extrude(PLATE_T+2)
                .translate((r*math.cos(math.radians(a)),r*math.sin(math.radians(a)),-1)))
# cable-tie slots (same as v1)
for sy in (1,-1):
    for yy in (7.5,16.5):
        y = y.cut(box(-25-ZL/2,-25+ZL/2,sy*yy-ZW/2,sy*yy+ZW/2,-1,PLATE_T+1))
for yy in (5.0,-5.0):
    y = y.cut(box(-44-ZL/2,-44+ZL/2,yy-ZW/2,yy+ZW/2,-1,PLATE_T+1))
for sy in (1,-1):
    for zz in (20.0,30.0):
        y = y.cut(box(ARM_BACK-1,ARM_FRONT+1,sy*8-ZW/2,sy*8+ZW/2,zz-ZL/2,zz+ZL/2))
y2 = y

if __name__ == "__main__":
    cq.exporters.export(y2,"horquilla_v2.stl")
    cq.exporters.export(y2,"horquilla_v2.step")
    bb = y2.val().BoundingBox()
    print(f"v2 {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} | vol {y2.val().Volume()/1000:.1f} cm3 | solids {len(y2.solids().vals())}")
