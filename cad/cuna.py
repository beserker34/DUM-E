import cadquery as cq, math
# Cradle frame:  x = along the tilt axis (x=0 face touching the horn, +x toward the board)
#                y = depth (+y = the direction the camera faces)
#                z = along the board (+z = camera end, -z = USB end)
# Tilt axis at (y=5, z=0)
BW, BL   = 28.2, 57.2        # board (measured by Ramces)
CLR      = 0.3               # side clearance, per side
WH, WF   = 3.0, 2.0          # horn-side wall / far wall
XE0      = WH + CLR          # board's left edge
XE1      = XE0 + BW          # right edge
XF0, XF1 = XE1 + CLR, XE1 + CLR + WF
PT       = 2.0               # back plate, y in [-PT, 0]; the pin tips rest on y=0
LIP0, LIP1 = 9.8, 11.3       # lips: 9.28 (pins+plastic+board) + 0.52 play
LIPO     = 0.8               # how far they overlap the board's edge
ZB, ZT   = -30.9, 32.6       # cradle ends
ZSTOP    = -28.9             # top face of the stops (the pin headers' plastic rests here)
ZPE      = -13.0             # end of the back plate (clears pins 15-20)
AY, AZ, R = 5.0, 0.0, 21.0   # axis and radius of the lobes

def box(x0,x1,y0,y1,z0,z1):
    return cq.Workplane("XY").box(x1-x0,y1-y0,z1-z0,centered=False).translate((x0,y0,z0))
def prism_yz(pts, x0, x1):   # polygon in (y,z) extruded along x  (YZ: normal +X, local=(Y,Z))
    return cq.Workplane("YZ").workplane(offset=x0).polyline(pts).close().extrude(x1-x0)
def cyl_x(y, z, d, x0, x1):
    return cq.Workplane("YZ").workplane(offset=x0).center(y, z).circle(d/2).extrude(x1-x0)

c = box(0, WH, -PT, LIP1, ZB, ZT)                         # horn-side wall
c = c.union(box(XF0, XF1, -PT, LIP1, ZB, ZT))             # far wall
c = c.union(box(WH, XF0, -PT, 0, ZPE, ZT))                # back plate
c = c.union(box(WH, XE0+LIPO, LIP0, LIP1, ZSTOP, ZT))     # left lip
c = c.union(box(XE1-LIPO, XF0, LIP0, LIP1, ZSTOP, ZT))    # right lip
c = c.union(box(WH, XE0+1.8, 5.9, 7.4, ZB, ZSTOP))        # left stop
c = c.union(box(XE1-1.8, XF0, 5.9, 7.4, ZB, ZSTOP))       # right stop

# lobes on the horn-side wall (out of the board's reach), 45-degree chamfer on +z for printing
def arc(y0, y1, n=24):       # lower arc (z<0) of the circle of radius R
    return [(y0+(y1-y0)*i/n, -math.sqrt(max(R**2-(y0+(y1-y0)*i/n-AY)**2,0))) for i in range(n+1)]
zf = math.sqrt(R**2-(LIP1-AY)**2)
front = [(LIP1, zf), (22.0, zf-(22.0-LIP1)), *arc(22.0, LIP1)]
zb = math.sqrt(R**2-(-PT-AY)**2)
back = [(-PT, zb), (-12.0, zb-10.0), *arc(-12.0, -PT)]
c = c.union(prism_yz(front, 0, WH)).union(prism_yz(back, 0, WH))

# holes
c = c.cut(cyl_x(AY, AZ, 8.0, -1, WH+0.5))                 # horn screw
c = c.cut(cyl_x(AY, AZ, 6.5, XF0-0.5, XF1+1))             # screwdriver access
for (ya, yb) in ((14.0, 20.0), (-10.0, -4.0)):
    for zz in (4.35, -4.35):                              # cable-tie slots beside the arm
        c = c.cut(box(-1, WH+1, ya, yb, zz-0.9, zz+0.9))
    c = c.cut(box(-1, WH+1, ya, yb, -1.2, 1.2))           # optional M2 slot over the arm
c = c.cut(box(-1, XF1+1, 7.9, 10.9, 28.9, 30.7))         # optional cable tie above the board
# window for future wires (right row, pins 3-9 = GPIO 1,2,42,41,40,39,38)
c = c.cut(box(XE1-3.4, XF0+0.1, -PT-0.1, 0.1, -1.3, 17.15))
# chamfers so the pin tips don't snag
ch = 1.0
c = c.cut(prism_yz([(0.01, ZT-ch), (0.01, ZT+0.1), (-ch-0.1, ZT+0.1)], WH-0.1, XF0+0.1))
c = c.cut(prism_yz([(0.01, ZPE+ch), (0.01, ZPE-0.1), (-ch-0.1, ZPE-0.1)], WH-0.1, XF0+0.1))
c = c.cut(prism_yz([(0.01, -1.3-ch), (0.01, -1.3+0.1), (-ch-0.1, -1.3+0.1)], XE1-3.4, XF0))
c = c.cut(prism_yz([(0.01, 17.15+ch), (0.01, 17.15-0.1), (-ch-0.1, 17.15-0.1)], XE1-3.4, XF0))
cuna = c

if __name__ == "__main__":
    cq.exporters.export(cuna, "cuna.step")
    impr = cuna.rotate((0,0,0),(1,0,0),180).translate((0,0,ZT))   # standing on its open end
    cq.exporters.export(impr, "cuna_imprimir.stl")
    bb = cuna.val().BoundingBox()
    print(f"cradle {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm | vol {cuna.val().Volume()/1000:.1f} cm3")
