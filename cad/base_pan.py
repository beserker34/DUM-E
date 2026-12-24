import cadquery as cq

# ---------- parameters ----------
SERVO_L   = 22.8     # measured by Ramces, 22 Dec 2026
SERVO_W   = 12.2
CLEAR     = 0.15     # validated with the calibration print
FLANGE_CC = 28.0     # flange hole spacing (standard 9 g servo)
SCREW_D   = 2.4      # M2 + clearance
SLOT_LEN  = 7.0      # slot, not a hole: tolerates error in FLANGE_CC

FOOT   = 90.0
H      = 30.0
WALL   = 3.0
TOP    = 3.0
COLLAR = 11.0        # collar hanging from the top that grips the servo
CWALL  = 2.5
FILLET = 6.0
CABLE_W = 5.0        # cable channel on the long faces

pl = SERVO_L + 2*CLEAR
pw = SERVO_W + 2*CLEAR

b = (cq.Workplane("XY").box(FOOT, FOOT, H, centered=(True,True,False))
       .edges("|Z").fillet(FILLET))

b = b.cut(cq.Workplane("XY")
            .box(FOOT-2*WALL, FOOT-2*WALL, H-TOP, centered=(True,True,False))
            .edges("|Z").fillet(FILLET-WALL).translate((0,0,-0.01)))

# collar, pointing down
b = b.union(cq.Workplane("XY")
              .box(pl+2*CWALL, pw+2*CWALL, COLLAR, centered=(True,True,False))
              .translate((0,0,H-TOP-COLLAR)))

# through pocket (top + collar)
b = b.cut(cq.Workplane("XY").box(pl, pw, TOP+COLLAR+2, centered=(True,True,False))
            .translate((0,0,H-TOP-COLLAR-1)))

# cable channels on all FOUR faces of the collar (collar only, not the top)
for s_ in (1,-1):
    b = b.cut(cq.Workplane("XY")
                .box(CABLE_W, CWALL+1.2, COLLAR+0.5, centered=(True,True,False))
                .translate((0, s_*(pw/2+CWALL/2-0.3), H-TOP-COLLAR-0.3)))
    b = b.cut(cq.Workplane("XY")
                .box(CWALL+1.2, CABLE_W, COLLAR+0.5, centered=(True,True,False))
                .translate((s_*(pl/2+CWALL/2-0.3), 0, H-TOP-COLLAR-0.3)))

# screw slots at the short ends (clear of the channels)
for s in (1,-1):
    b = b.cut(cq.Workplane("XY").slot2D(SLOT_LEN, SCREW_D, 0).extrude(TOP+2)
                .translate((s*FLANGE_CC/2, 0, H-TOP-1)))

# cable pass-through in the top
b = b.cut(cq.Workplane("XY").slot2D(28.0, 7.0, 0).extrude(TOP+2)
            .translate((0, 28.0, H-TOP-1)))

# cable exits through two adjacent walls (each cuts only its own wall)
# XZ: normal -Y | YZ: normal +X  (verified with cq.Plane.named)
b = b.cut(cq.Workplane("XZ").slot2D(18.0, 10.0, 0).extrude(WALL+2)
            .translate((0, -FOOT/2+WALL+1, 9.0)))
b = b.cut(cq.Workplane("YZ").slot2D(18.0, 10.0, 0).extrude(WALL+2)
            .translate((-FOOT/2-1, 0, 9.0)))

cq.exporters.export(b, "base_pan.stl")
cq.exporters.export(b, "base_pan.step")
print(f"base {FOOT}x{FOOT}x{H} | pocket {pl:.2f}x{pw:.2f} | collar {COLLAR} | grip {TOP+COLLAR}")
