import cadquery as cq, math

# ---------- servo (measured by Ramces / validated in PLA) ----------
SERVO_L, SERVO_W = 22.8, 12.2
CLEAR    = 0.15
pl = SERVO_L + 2*CLEAR      # 23.10  -> vertical on the arm
pw = SERVO_W + 2*CLEAR      # 12.50  -> horizontal on the arm
FLANGE_CC = 28.0
PILOT_W   = 1.7             # pilot: the servo's self-tapping screw or M2 straight into PLA
SLOT_LEN  = 7.0             # slot: absorbs error in FLANGE_CC

# ---------- plate that sits on the pan servo's horn ----------
PLATE_T  = 5.0
PX0, PX1 = -50.0, 20.0
PY       = 19.0
HUB_D    = 8.0              # center screw pass-through + horn hub
RAD_R0, RAD_R1, RAD_W = 6.0, 16.0, 2.4

# ---------- single arm ----------
ARM_FRONT = -30.0           # face the flanges rest on
ARM_T     = 6.0
ARM_HW    = 12.0
POCKET_Z  = PLATE_T + 42.0  # pocket center
ARM_TOP   = POCKET_Z + FLANGE_CC/2 + SLOT_LEN/2 + 3.5

G_LEN, G_H, G_HW = 11.0, 20.0, 4.0   # front gusset
ZW, ZL = 2.2, 3.5                    # cable-tie slots

def box(x0,x1,y0,y1,z0,z1):
    return cq.Workplane("XY").box(x1-x0,y1-y0,z1-z0,centered=False).translate((x0,y0,z0))

plate  = box(PX0,PX1,-PY,PY,0,PLATE_T).edges("|Z").fillet(6.0)
arm    = box(ARM_FRONT-ARM_T,ARM_FRONT,-ARM_HW,ARM_HW,0,ARM_TOP).edges("|X").edges(">Z").fillet(8.0)
gusset = (cq.Workplane("XZ")      # normal -Y, local y = +Z (verified)
            .polyline([(ARM_FRONT,PLATE_T),(ARM_FRONT+G_LEN,PLATE_T),(ARM_FRONT,PLATE_T+G_H)]).close()
            .extrude(G_HW, both=True))
y = plate.union(arm).union(gusset)

# tilt servo pocket (through)
y = y.cut(box(ARM_FRONT-ARM_T-1,ARM_FRONT+1,-pw/2,pw/2,POCKET_Z-pl/2,POCKET_Z+pl/2))
# pilot slots for the flanges (YZ: normal +X, local y = +Z)
for s in (1,-1):
    y = y.cut(cq.Workplane("YZ").slot2D(SLOT_LEN,PILOT_W,90).extrude(ARM_T+4)
                .translate((ARM_FRONT-ARM_T-2,0,POCKET_Z+s*FLANGE_CC/2)))
# mount to the pan servo's horn
y = y.cut(cq.Workplane("XY").circle(HUB_D/2).extrude(PLATE_T+2).translate((0,0,-1)))
for a in (0,90,180,270):
    r=(RAD_R0+RAD_R1)/2
    y = y.cut(cq.Workplane("XY").slot2D(RAD_R1-RAD_R0,RAD_W,a).extrude(PLATE_T+2)
                .translate((r*math.cos(math.radians(a)),r*math.sin(math.radians(a)),-1)))
# cable-tie slots: plate in front of the arm, plate behind the arm, and the arm
for sy in (1,-1):
    for yy in (7.5,16.5):
        y = y.cut(box(-25-ZL/2,-25+ZL/2,sy*yy-ZW/2,sy*yy+ZW/2,-1,PLATE_T+1))
for yy in (5.0,-5.0):
    y = y.cut(box(-44-ZL/2,-44+ZL/2,yy-ZW/2,yy+ZW/2,-1,PLATE_T+1))
for sy in (1,-1):
    for zz in (20.0,30.0):
        y = y.cut(box(ARM_FRONT-ARM_T-1,ARM_FRONT+1,sy*8-ZW/2,sy*8+ZW/2,zz-ZL/2,zz+ZL/2))

if __name__ == "__main__":
    cq.exporters.export(y,"horquilla_voladizo.stl")
    cq.exporters.export(y,"horquilla_voladizo.step")
    print(f"plate {PX1-PX0:.0f}x{2*PY:.0f}x{PLATE_T:.0f} | arm height {ARM_TOP:.1f} | pocket center z={POCKET_Z:.1f}")
