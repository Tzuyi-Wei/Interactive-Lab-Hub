"""Mechanical flower v3: compact hub, servo pod underneath, 5 arms with 3 wire sockets.
Coordinates: Z up, hinge axes at z=0, arm k lies in the vertical plane at angle k*72 deg.
Crank plane = XZ plane (y=0). Servo body on +y side."""
import math, cadquery as cq

N = 5
RH, D, L, RS = 36.0, 16.0, 22.0, 17.0       # hinge radius, lever, link c-c, ring pin radius
T, GAP, PIN, PIN_TAP = 4.0, 4.6, 4.3, 3.3
ROD_D, ROD_ID, BUSH_D, RING_BORE = 19.0, 10.0, 19.45, 19.25
R_CR = 19.3                                   # Miuzei metal horn hole radius
US, LINK2 = -R_CR, 30.0                       # shaft x, connecting link c-c
ROD_PIN_CLOSED = -72.5                        # rod bottom pin z at closed
ROD_TOP_CLOSED = 15.0
HUB_FLOOR = (-49.0, -45.0)
ZSH = None                                    # servo shaft z (solved below)

def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, y0, z0))
def cyl_z(r, z0, z1, x=0, y=0):
    return cq.Workplane("XY").circle(r).extrude(z1-z0).translate((x, y, z0))
def cyl_y(r, x, z, y0, y1):
    return cq.Workplane("XZ").center(x, z).circle(r).extrude(-(y1-y0)).translate((0, y0, 0))
def cyl_x(r, y, z, x0, x1):
    return cq.Workplane("YZ").center(y, z).circle(r).extrude(x1-x0).translate((x0, 0, 0))
def rot_z(s, deg): return s.rotate((0, 0, 0), (0, 0, 1), deg)

def ring_pin_z(th):
    t = math.radians(th); px = RH-D*math.cos(t); pz = D*math.sin(t)
    return pz - math.sqrt(L*L-(px-RS)**2)
Z0 = ring_pin_z(0)                            # -21.8
def lift(th): return ring_pin_z(th) - Z0

# --- crank: pin path for rod pin z; choose shaft z so the sweep is symmetric ---
def crank_pin(phi, zs):
    return (US + R_CR*math.cos(math.radians(phi)), zs + R_CR*math.sin(math.radians(phi)))
def solve_phi(zrod, zs, lo=-89, hi=89):
    best = None
    for i in range(int((hi-lo)*20)+1):
        p = lo + i/20; cu, cz = crank_pin(p, zs)
        if cz > zrod: continue
        e = abs(math.hypot(cu, zrod-cz) - LINK2)
        if best is None or e < best[0]: best = (e, p, cu, cz)
    return best
STROKE = lift(70)
mid = ROD_PIN_CLOSED + STROKE/2
ZSH = mid - math.sqrt(LINK2**2 - 0)          # crank horizontal at mid stroke
TOP = 10.7                                    # servo top face y (horn arm y 6.6..9.6)

# ---------------- parts ----------------
def hub():
    h = cyl_z(31, HUB_FLOOR[0], -8).cut(cyl_z(27, HUB_FLOOR[1], -7))
    h = h.union(cyl_z(BUSH_D/2+4, HUB_FLOOR[0], -31)).cut(cyl_z(BUSH_D/2, HUB_FLOOR[0]-1, -30))
    w = (2*T+GAP)/2
    for k in range(N):
        lug = box(29, 42, -w, w, -20, 6).cut(box(28, 43, -GAP/2, GAP/2, -21, 7)).cut(cyl_y(PIN/2, RH, 0, -10, 10))
        h = h.union(rot_z(lug, k*360/N))
    for a in (45, 135, 225, 315):             # M3 holes to the pod
        x, y = 24*math.cos(math.radians(a)), 24*math.sin(math.radians(a))
        h = h.cut(cyl_z(1.6, HUB_FLOOR[0]-1, HUB_FLOOR[1]+1, x, y))
    return h

def rod_shape():
    zb = ROD_PIN_CLOSED - 6
    r = cyl_z(ROD_D/2, ROD_PIN_CLOSED + 6, ROD_TOP_CLOSED).cut(cyl_z(ROD_ID/2, ROD_PIN_CLOSED, ROD_TOP_CLOSED+1))
    tongue = box(-6, 6, -T/2, T/2, zb, ROD_PIN_CLOSED + 7).edges("|Y").fillet(2.5).cut(cyl_y(PIN/2, 0, ROD_PIN_CLOSED, -5, 5))
    r = r.union(tongue)
    r = r.cut(cyl_x(4, 0, ROD_PIN_CLOSED + 12, -12, 0))          # wire exit (-x side)
    r = r.cut(cyl_x(1.25, 0, -21.8 + 3, 0, 12))                    # M3 set-screw pilot under the ring
    return r

def ring_shape():
    zc = Z0
    r = cyl_z(13, zc-8, zc+8).cut(cyl_z(RING_BORE/2, zc-9, zc+9))
    for k in range(N):
        tg = box(11, 21, -T/2, T/2, zc-5, zc+5).cut(cyl_y(PIN_TAP/2 if False else PIN/2, RS, zc, -5, 5))
        r = r.union(rot_z(tg, k*360/N))
    r = r.cut(rot_z(cyl_x(1.25, 0, zc+3 - 3, 8, 16), 36))          # M3 set screw between tongues
    return r

def arm_shape():
    wp = lambda: cq.Workplane("XZ")
    a = wp().center(RH - D/2, 0).slot2D(D+10, 10).extrude(T/2, both=True)
    a = a.union(wp().center(RH, 12).slot2D(24+10, 10, angle=90).extrude(T/2, both=True))
    blk = box(RH-4, RH+4, -9, 9, 22, 40).edges("|Z").fillet(2)
    a = a.union(blk)
    for y in (-5.5, 0, 5.5):
        a = a.cut(cyl_z(1.0, 40-18, 41, RH, y))                     # 2.0 mm wire sockets, 18 deep
    a = a.cut(cyl_y(PIN/2, RH, 0, -6, 6)).cut(cyl_y(PIN/2, RH-D, 0, -6, 6))
    return a

def bar(cc, w, hole_a, hole_b, t=T):
    b = cq.Workplane("XY").slot2D(cc+w, w).extrude(t).translate((0, 0, -t/2))
    return b.cut(cyl_z(hole_a/2, -5, 5, -cc/2, 0)).cut(cyl_z(hole_b/2, -5, 5, cc/2, 0))
def link_A(): return bar(L, 8, PIN, PIN)
def link_B(): return bar(L, 8, PIN_TAP, PIN)          # hole_a end goes to the ring
def con_link(): return bar(LINK2, 8, 3.2, PIN)        # M3 end on horn, M4 end on rod

def servo_body():
    s = box(US-9.9, US+9.9, TOP, TOP+40.9, ZSH-10, ZSH+30.4)
    zc = ZSH-10+20.2
    s = s.union(box(US-9.9, US+9.9, TOP+13-2.5, TOP+13, zc-28.2, zc+28.2))
    return s.union(cyl_y(3, US, ZSH, TOP-4.1, TOP))
def horn(phi):
    h = cq.Workplane("XZ").center(R_CR/2, 0).slot2D(R_CR+8, 8).extrude(-3).translate((0, 6.6, 0))
    h = h.cut(cyl_y(1.6, R_CR, 0, 0, 20)).rotate((0, 0, 0), (0, 1, 0), -phi)
    return h.translate((US, 0, ZSH))

POD = dict(x0=-42, x1=26, y0=-24, y1=60, z0=ZSH-24, z1=HUB_FLOOR[0])
def pod():
    p = POD; t = 4
    top = box(p['x0'], p['x1'], p['y0'], p['y1'], p['z1']-t, p['z1']).cut(cyl_z(16, p['z1']-t-1, p['z1']+1))
    floor = box(p['x0'], p['x1'], p['y0'], p['y1'], p['z0'], p['z0']+t)
    back = box(p['x0'], p['x1'], p['y1']-t, p['y1'], p['z0'], p['z1'])
    left = box(p['x0'], p['x0']+t, p['y0'], p['y1'], p['z0'], p['z1'])
    right = box(p['x1']-t, p['x1'], p['y0'], p['y1'], p['z0'], p['z1'])
    pd = top.union(floor).union(back).union(left).union(right)
    # servo plate (tabs rest on y = TOP+13)
    y0 = TOP+13; zc = ZSH-10+20.2
    plate = box(p['x0']+t, 0, y0, y0+5, p['z0']+t, p['z1']-t).cut(box(US-10.2, US+10.2, y0-1, y0+6, zc-20.5, zc+20.5))
    for xx in (US-4.95, US+4.95):
        for zz in (zc-23.9, zc+23.9):
            plate = plate.cut(cq.Workplane("XZ").center(xx, zz).slot2D(7.2, 3.2, angle=90).extrude(-10).translate((0, y0-2, 0)))
    pd = pd.union(plate)
    for a in (45, 135, 225, 315):
        x, y = 24*math.cos(math.radians(a)), 24*math.sin(math.radians(a))
        pd = pd.cut(cyl_z(1.6, p['z1']-t-1, p['z1']+1, x, y))
    # stem socket for 1 in PVC under the axis
    pd = pd.union(cyl_z(21, p['z0']-40, p['z0']+0.1)).cut(cyl_z(33.8/2, p['z0']-41, p['z0']+t+1))
    return pd

def stamen_cap():
    c = cyl_z(16, ROD_TOP_CLOSED-12, ROD_TOP_CLOSED+6).cut(cyl_z(RING_BORE/2, ROD_TOP_CLOSED-13, ROD_TOP_CLOSED))
    c = c.cut(cyl_z(ROD_ID/2, ROD_TOP_CLOSED-1, ROD_TOP_CLOSED+7))
    for i in range(12):
        a = math.radians(i*30); c = c.cut(cyl_z(1.1, ROD_TOP_CLOSED-2, ROD_TOP_CLOSED+7, 12*math.cos(a), 12*math.sin(a)))
    return c

def place_bar(shape, p0, p1, t, plane_deg):
    (u0, z0), (u1, z1) = p0, p1; ang = math.degrees(math.atan2(z1-z0, u1-u0))
    s = shape.rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 1, 0), -ang).translate(((u0+u1)/2, t, (z0+z1)/2))
    return rot_z(s, plane_deg)

def bolt(length, side, stack, nut=True, head_r=3.5, head_h=4, nut_r=4.05, nut_h=5, shank_r=2):
    s = cyl_y(head_r, 0, 0, stack/2, stack/2+head_h).union(cyl_y(shank_r, 0, 0, stack/2-length, stack/2))
    if nut: s = s.union(cyl_y(nut_r, 0, 0, -stack/2-nut_h, -stack/2))
    return s if side > 0 else s.mirror("XZ")

def scene(th):
    dz = lift(th); t = math.radians(th)
    P = (RH-D*math.cos(t), D*math.sin(t)); S = (RS, ring_pin_z(th))
    rodpin = (0, ROD_PIN_CLOSED + dz)
    e, phi, cu, cz = solve_phi(rodpin[1], ZSH)
    fixed = {"hub": hub(), "pod": pod(), "servo": servo_body()}
    mov = {"rod": rod_shape().translate((0, 0, dz)), "ring": ring_shape().translate((0, 0, dz)),
           "cap": stamen_cap().translate((0, 0, dz)), "horn": horn(phi),
           "conlink": place_bar(con_link(), (cu, cz), rodpin, 4.3, 0)}
    bolts = {}
    for k in range(N):
        ang = k*360/N
        mov[f"arm{k}"] = rot_z(arm_shape().rotate((RH, 0, 0), (RH, 1, 0), th), ang)
        mov[f"linkA{k}"] = place_bar(link_A(), S, P, 4.3, ang)
        mov[f"linkB{k}"] = place_bar(link_B(), S, P, -4.3, ang)
        bolts[f"bh{k}"] = rot_z(bolt(20, 1, 2*T+GAP).translate((RH, 0, 0)), ang)
        bolts[f"bp{k}"] = rot_z(bolt(20, 1, 2*T+GAP).translate((P[0], 0, P[1])), ang)
        bolts[f"bs{k}"] = rot_z(bolt(12, 1, 2*T+GAP, nut=False).translate((S[0], 0, S[1])), ang)
    bolts["brod"] = bolt(16, -1, 8.6).translate((0, 2.15, rodpin[1]))
    bolts["bhorn"] = cyl_y(1.5, cu, cz, -2, 12.2).union(cyl_y(2.75, cu, cz, -0.5, 2.3)).union(cyl_y(3.2, cu, cz, 9.6, 12.0))
    return fixed, mov, bolts, (e, phi)
