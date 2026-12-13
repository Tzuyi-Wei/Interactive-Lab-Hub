import math, os
import cadquery as cq

OUT = "/home/claude/flower/out"
os.makedirs(OUT, exist_ok=True)

# ---- variables (same as the tutorial) ----
N = 6
R_OUT, WALL, H = 75.0, 5.0, 110.0
RH, D, L, RS = 50.0, 25.0, 30.0, 20.0
T, GAP, PIN = 4.0, 4.6, 4.3
TUBE, TUBE_HOLE_FIX, PVC_HOLE = 19.05, 19.25, 33.8
TUBE_HOLE_MOVE = 19.45


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl_z(r, z0, z1, x=0, y=0):
    return cq.Workplane("XY").circle(r).extrude(z1 - z0).translate((x, y, z0))


def cyl_y(r, x, z, y0, y1):
    return cq.Workplane("XZ").center(x, z).circle(r).extrude(-(y1 - y0)).translate((0, y0, 0))


def cyl_x(r, y, z, x0, x1):
    return cq.Workplane("YZ").center(y, z).circle(r).extrude(x1 - x0).translate((x0, 0, 0))


def rot_z(s, deg):
    return s.rotate((0, 0, 0), (0, 0, 1), deg)


# ---- 1. housing ----
def housing():
    body = cyl_z(R_OUT, -H, 0).cut(cyl_z(R_OUT - WALL, -H + WALL, 0.1))
    body = body.union(cyl_z(16, -H + WALL, -85))                       # boss
    body = body.union(cyl_z(21, -150, -H)).cut(cyl_z(PVC_HOLE / 2, -150.1, -H))  # sleeve
    body = body.cut(cyl_z(TUBE_HOLE_FIX / 2, -151, -80))               # centre hole
    body = body.cut(cyl_x(1.25, 0, -95, 5, 20))                       # M3 set-screw hole
    for k in range(N):
        lug = box(42, 71, -(2 * T + GAP) / 2, (2 * T + GAP) / 2, -12, 7)
        lug = lug.cut(cyl_y(PIN / 2, RH, 0, -10, 10))
        body = body.union(rot_z(lug, k * 60))
        body = body.cut(rot_z(box(40, 77, -GAP / 2, GAP / 2, -15, 10), k * 60))
    return body


# ---- 2. post (aluminium tube, bought) ----
def post():
    p = cyl_z(TUBE / 2, -140, 95).cut(cyl_z(15.9 / 2, -141, 96))
    return p.cut(cyl_x(5, 0, -70, 0, 15))


# ---- 3. inner petal seat ----
def seat():
    s = cyl_z(20, 80, 100)
    s = s.cut(cyl_z(TUBE_HOLE_FIX / 2, 79.9, 95)).cut(cyl_z(5, 94, 100.1))
    for i in range(5):
        for a in (90 - 12 + 72 * i, 90 + 12 + 72 * i):
            r = math.radians(a)
            s = s.cut(cyl_z(1.65, 85, 100.1, 14 * math.cos(r), 14 * math.sin(r)))
    return s.cut(cyl_x(1.25, 0, 87.5, 0, 25))


# ---- 4. slider ring (closed position) ----
def ring():
    r = cyl_z(18, -41.6, -17.6).cut(cyl_z(TUBE_HOLE_MOVE / 2, -42, -17))
    w = (2 * 3 + GAP) / 2
    for k in range(N):
        ear = box(14, 25, -w, w, -35.6, -23.6)
        r = r.union(rot_z(ear, k * 60))
        cut = box(15.5, 27, -GAP / 2, GAP / 2, -37, -22).union(cyl_y(PIN / 2, RS, -29.6, -10, 10))
        r = r.cut(rot_z(cut, k * 60))
    tab = box(14, 41, -w, w, -53.6, -35.6)
    tab = tab.cut(box(15.5, 43, -GAP / 2, GAP / 2, -56, -37)).cut(cyl_y(PIN / 2, 36, -47.6, -10, 10))
    r = r.union(rot_z(tab, 30))
    return r.cut(cyl_z(TUBE_HOLE_MOVE / 2, -60, -17))


# ---- flat bars: link / pushrod / crank (laid flat in XY, centred) ----
def bar(cc, width, hole_a=PIN / 2, hole_b=PIN / 2):
    b = cq.Workplane("XY").slot2D(cc + width, width).extrude(T).translate((0, 0, -T / 2))
    b = b.cut(cyl_z(hole_a, -5, 5, -cc / 2, 0)).cut(cyl_z(hole_b, -5, 5, cc / 2, 0))
    return b


def link():
    return bar(L, 8)


def pushrod():
    return bar(36, 8)


def crank():
    return bar(18, 10, hole_a=1.6)          # hole_a = horn screw (centre), hole_b = crank pin


# ---- 7. petal arm (petal 1, closed, in XZ plane) ----
def arm():
    wp = lambda: cq.Workplane("XZ")
    a = wp().center(37.5, 0).slot2D(35, 10).extrude(T / 2, both=True)
    a = a.union(wp().center(50, 30).slot2D(70, 10, angle=90).extrude(T / 2, both=True))
    a = a.cut(cyl_y(PIN / 2, RH, 0, -5, 5)).cut(cyl_y(PIN / 2, RH - D, 0, -5, 5))
    for z in (18, 30, 42, 54):
        a = a.cut(cyl_y(1.65, RH, z, -5, 5))
    return a


# ---- 8. servo dummy + servo mount (built in the 30 deg plane: X=u, Y=t) ----
def servo_dummy():
    s = box(18, 38, 14, 54.5, -97, -57)
    s = s.union(box(18, 38, 26, 28.5, -104, -50))            # mounting tabs (approx.)
    s = s.union(cyl_y(3, 28, -67, 8, 14))                     # output shaft
    return rot_z(s, 30)


def servo_mount():
    p = box(10, 46, 28.5, 33.5, -105, -46)
    p = p.cut(box(17.75, 38.25, 28, 34, -97.25, -56.75))
    for z in (-52.25, -101.75):                               # typical hole spacing - VERIFY
        for u in (23, 33):
            p = p.cut(cyl_y(1.25, u, z, 28, 34))
    foot = box(10, 46, 33.5, 48, -105, -100)
    for u in (16, 40):
        foot = foot.cut(cyl_z(1.6, -106, -99, u, 42))
    return rot_z(p.union(foot), 30)


# ---- placement helpers for the assembly ----
def place_bar(shape, p0, p1, t_center, plane_deg):
    """put a flat XY bar so its holes sit on p0, p1 (u,z) in the vertical plane at plane_deg"""
    (u0, z0), (u1, z1) = p0, p1
    ang = math.degrees(math.atan2(z1 - z0, u1 - u0))
    s = shape.rotate((0, 0, 0), (1, 0, 0), 90)               # lay into XZ plane, thickness along Y
    s = s.rotate((0, 0, 0), (0, 1, 0), -ang)
    s = s.translate(((u0 + u1) / 2, t_center, (z0 + z1) / 2))
    return rot_z(s, plane_deg)


parts = {
    "01_housing": housing(),
    "02_post_aluminium_tube": post(),
    "03_inner_petal_seat": seat(),
    "04_slider_ring": ring(),
    "05_link": link(),
    "06_pushrod": pushrod(),
    "07_crank": crank(),
    "08_petal_arm": arm(),
    "09_servo_mount": servo_mount(),
    "10_servo_DS3218_dummy": servo_dummy(),
}
for name, shp in parts.items():
    cq.exporters.export(shp, f"{OUT}/{name}.step")
    if not name.startswith(("02", "10")):
        cq.exporters.export(shp, f"{OUT}/{name}.stl", tolerance=0.05, angularTolerance=0.1)
    print(name, "ok", round(shp.val().Volume() / 1000, 1), "cm3")

# ---- assembly (flower closed) ----
asm = cq.Assembly(name="mechanical_flower_head")
grey, blue, green = cq.Color(0.85, 0.85, 0.82), cq.Color(0.3, 0.55, 0.9), cq.Color(0.3, 0.75, 0.55)
asm.add(parts["01_housing"], name="housing", color=grey)
asm.add(parts["02_post_aluminium_tube"], name="post", color=green)
asm.add(parts["03_inner_petal_seat"], name="seat", color=grey)
asm.add(parts["04_slider_ring"], name="ring", color=blue)
asm.add(parts["09_servo_mount"], name="servo_mount", color=grey)
asm.add(parts["10_servo_DS3218_dummy"], name="servo", color=green)
for k in range(N):
    asm.add(rot_z(parts["08_petal_arm"], k * 60), name=f"arm_{k+1}", color=blue)
    asm.add(place_bar(parts["05_link"], (RS, -29.6), (RH - D, 0), 0, k * 60), name=f"link_{k+1}", color=blue)
asm.add(place_bar(parts["06_pushrod"], (34.16, -83.91), (36, -47.6), 0, 30), name="pushrod", color=blue)
asm.add(place_bar(parts["07_crank"], (28, -67), (34.16, -83.91), 4, 30), name="crank", color=blue)
asm.save(f"{OUT}/00_assembly_closed.step")
print("assembly ok")
