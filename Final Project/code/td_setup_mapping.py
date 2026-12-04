# Projection mapping onto the real flower. Run td_setup_emotion.py first, then in the Textport:
#   exec(open('/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/td_setup_mapping.py').read())
# Running it again rebuilds /project1/mapping (your alignment is kept in mapping_calib.json).
#
# The projector lights the wall and the flower in front of it. The picture it gets (/project1/mapping/out):
#   - the emotion screen (lines, particles, words), but NOT where the flower is (no lines on the petals)
#   - on the flower: a water-ripple pattern in the emotion colour, the petal edges glowing
#   - particles that leave the flower's edge and drift out onto the wall
# The flower shape opens and closes with the real petals (flower_brain.py sends /petals; the shape
# moves at the servo's speed so it stays on the petals).
#
# Aligning, like MadMapper (TouchDesigner's Kantan Mapper):
#   The flower (petals + its particles) is drawn into a square picture, /project1/mapping/flower_layer,
#   flower in the middle, opening and closing in it. In Kantan you draw a shape over the real flower
#   on the projector and fill it with that picture:
#   1. select /project1/mapping/kantan/kantanMapper, page Kantan, press Open
#   2. add a shape (a quad is easiest; polygons / bezier outlines work too), drag its points onto the flower,
#      set the shape's texture to /project1/mapping/flower_layer
#   3. Align page here: Calibrate on shows only the flower outline (easier to line up), Testopen 0 / 1
#      shows the closed / open size; Movepetals on = the real flower follows Testopen (run the Pi side
#      alone: ./start_demo.sh calibrate). Closedsize = closed petals compared with open.
#   4. Cmd+S saves Kantan's shapes in the project; rebuilding also keeps them (mapping_kantan.tox).
#   The wall picture (lines, words) has its own warp: /project1/mapping/stoner_wall (Stoner, drag corners).
#   Align / Look values are saved at once to mapping_calib.json.

import json
import math
import os
import socket

CODE_DIR = '/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code'
CALIB_FILE = os.path.join(CODE_DIR, 'mapping_calib.json')
KANTAN_FILE = os.path.join(CODE_DIR, 'mapping_kantan.tox')   # your Kantan Mapper shapes
STONER_FILE = os.path.join(CODE_DIR, 'mapping_stoner.tox')   # your hand warp (Stoner), kept across rebuilds
W, H = 1280, 720            # same as the emotion screen (TouchDesigner Non-Commercial max 1280)
TEX = 720                   # the flower picture (square) that Kantan puts on the real flower
PART_TEX = 360              # particles are drawn at half size, then smoothed up (soft round dots)
FILL = 0.8                  # open petals reach 80% of the way to the picture's edge
PI_HOST, PI_PORT = 'alison.local', 7000
SERVO_RATE = 1 / 1.75       # petals: fully closed -> open takes ~1.75 s (flower_osc.py: 40 deg/s, 70 deg)

# alignment (Align page) - defaults until you calibrate
ALIGN = dict(Rotate=90.0, Petals=6, Closedsize=0.45, Widthclosed=0.5, Widthopen=0.3, Tip=0.8, Layer=0.6)
# Closedsize = closed petal length / open, Width = petal width / length, Tip = where a petal is widest (low = near the
# base, pointed tip; 1 = in the middle), Layer = size of the second ring of petals between them (0 = none)
# look (Look page)
LOOK = dict(Brightness=1.0, Water=1.0, Veins=0.5, Edge=0.8, Particles=1.0, Cutmargin=0.03)

# per state: (flower light 0-1, particles leaving the flower 0-1)
STATES = {
    'idle':     (0.55, 0.35),   # a breathing glow with a few particles: something is there
    'greet':    (0.7, 0.35),
    'listen':   (0.55, 0.2),    # + the visitor's voice
    'process':  (0.5, 0.15),    # + a slow pulse while it "feels the words"
    'bloom':    (1.0, 1.0),     # + the kick
    'farewell': (0.45, 0.4),
    'cooldown': (0.3, 0.15),
}
PART_MAX = 3000
PART_RATE = 500             # particles a second at full flow
PART_LIFE = (2.5, 5.0)      # seconds
PART_SPEED = (0.15, 0.45)   # picture units a second, outwards from the edge
PART_SWIRL = 0.35           # how much they curl as they drift
PART_KICK = 1.5             # extra speed + particles on a kick
# particles from the edge of the Kantan shape (Fill mode)
EDGE_MAX = 8000
EDGE_RATE = 1500            # a second at full flow
EDGE_SOFT = 1.5             # blur in pixels (low = crisp dots)
EDGE_GAIN = 2.5             # brightness

emotion = op('/project1/emotion')
if emotion is None:
    raise RuntimeError('run td_setup_emotion.py first, it makes /project1/emotion')

root = op('/project1')
old = root.op('mapping')
if old:
    for box in old.children:                    # keep the hand warps you made
        if box.name.startswith('stoner_'):
            box.save(os.path.join(CODE_DIR, 'mapping_%s.tox' % box.name))
        if box.name == 'kantan':                 # your Kantan shapes
            box.save(KANTAN_FILE)
    if old.op('stoner') is not None:            # (the single warp of the first version)
        old.op('stoner').save(STONER_FILE)
    old.destroy()
base = root.create(baseCOMP, 'mapping')
base.nodeX, base.nodeY = 0, -400


def place(node, x, y):
    node.nodeX, node.nodeY = x, y
    node.viewer = True
    return node


# --- the alignment, as parameters on /project1/mapping (saved to mapping_calib.json) ----------
saved = {}
if os.path.exists(CALIB_FILE):
    try:
        saved = json.load(open(CALIB_FILE))
    except ValueError:
        print('mapping_calib.json is broken - using the defaults')
# each petal on its own (petal editor): length x, turn (degrees), width x - 1 / 0 / 1 = as the Align page
MAX_PETALS = 12
petal_table = place(base.create(tableDAT, 'petals'), 0, 550)
petal_table.clear()
petal_table.appendRow(['len', 'ang', 'wid'])
for i in range(MAX_PETALS):
    row = (saved.get('petals') or [])[i:i + 1]
    petal_table.appendRow([round(v, 4) for v in row[0]] if row else [1, 0, 1])
page = base.appendCustomPage('Align')
page.appendToggle('Calibrate', label='Calibrate (outline only)')
page.appendFloat('Testopen', label='Test open (0 closed - 1 open)')
page.appendToggle('Movepetals', label='Move the real petals with Test open')
RANGES = dict(Centerx=(-1.8, 1.8), Centery=(-1, 1), Squash=(0.2, 1.5), Rotate=(0, 360),
              Petals=(3, 12), Closedsize=(0.1, 1), Widthclosed=(0.05, 1), Sizeopen=(0.02, 1),
              Widthopen=(0.05, 1), Tip=(0.3, 1.5), Layer=(0, 1), Brightness=(0, 2), Water=(0, 2), Veins=(0, 1),
              Edge=(0, 2), Particles=(0, 3), Cutmargin=(0, 0.3))
for name in ALIGN:
    (page.appendInt if name == 'Petals' else page.appendFloat)(name)
look_page = base.appendCustomPage('Look')
look_page.appendToggle('Fill', label='Fill the whole Kantan shape (no drawn petals)')
base.par.Fill = saved.get('Fill', True)
look_page.appendToggle('Showball', label='Show the line ball on the wall')
base.par.Showball = saved.get('Showball', False)
for name in LOOK:
    look_page.appendFloat(name)
for name, value in list(ALIGN.items()) + list(LOOK.items()):
    p = getattr(base.par, name)
    p.normMin, p.normMax = RANGES[name]
    p.val = saved.get(name, value)
base.par.Testopen.normMin, base.par.Testopen.normMax = 0, 1

save_dat = place(base.create(parameterexecuteDAT, 'save_alignment'), 0, 400)
save_dat.par.op = base.path
save_dat.par.pars = ' '.join(list(ALIGN) + list(LOOK) + ['Fill', 'Showball'])
save_dat.par.valuechange = True
save_dat.text = '''import json
def onValueChange(par, prev):
    o = par.owner
    data = {p.name: p.eval() for p in o.customPars if p.name in %r + ['Fill', 'Showball']}
    t = o.op('petals')
    data['petals'] = [[float(t[i, c].val) for c in range(3)] for i in range(1, t.numRows)]
    with open(%r, 'w') as f:
        json.dump(data, f, indent=1)
    return
''' % (list(ALIGN) + list(LOOK), CALIB_FILE)

# --- drive: petals (at the servo's speed), light, particle flow, kick -----------------------
try:
    pi_ip = socket.gethostbyname(PI_HOST)
except OSError:
    pi_ip = PI_HOST
to_pi = place(base.create(oscoutDAT, 'to_pi'), 0, 250)   # only used by Movepetals while calibrating
for name in ('netaddress', 'address'):     # (the DAT and CHOP name it differently)
    if hasattr(to_pi.par, name):
        setattr(to_pi.par, name, pi_ip)
to_pi.par.port = PI_PORT

DRIVE_CODE = '''
import math
STATES = %(states)r
RATE = %(rate)r
state = {'open': 0.0, 'light': 0.0, 'emit': 0.0, 't': None, 'sent': 0.0}

def onSetupParameters(scriptOp):
    return

def onPulse(par):
    return

def onCook(scriptOp):
    m = parent()
    now = absTime.seconds
    dt = 0 if state['t'] is None else min(0.1, max(0.0, now - state['t']))
    state['t'] = now
    status = op('/project1/emotion/status')
    name = status['state', 1].val
    calibrate = m.par.Calibrate.eval()
    cell = status['petals', 1]        # (missing if td_setup_emotion.py is older than the mapping)
    want = m.par.Testopen.eval() if calibrate else float(cell.val if cell is not None else 0)
    step = RATE * dt
    state['open'] += max(-step, min(step, want - state['open']))
    if calibrate and m.par.Movepetals.eval() and now - state['sent'] > 0.1:
        op('to_pi').sendOSC('/open', [float(want)])
        state['sent'] = now

    light, emit = STATES.get(name, STATES['idle'])
    voice = op('/project1/emotion/voice_smooth')['voice'].eval()
    kick = op('/project1/emotion/orb/kick')['kick'].eval()
    if name == 'idle':
        light *= 0.75 + 0.25 * math.sin(now * 1.2)
    elif name == 'listen':
        light += 0.4 * voice
        emit += 0.5 * voice
    elif name == 'process':
        light *= 0.6 + 0.4 * (0.5 - 0.5 * math.cos(now * 2 * math.pi / 2.5))
    elif name == 'bloom':
        light *= 0.85 + 0.15 * kick
    if calibrate:
        light, emit = 1.0, 0.0
    k = min(1.0, dt * 2.5)               # ~0.4 s smoothing between states
    state['light'] += k * (light - state['light'])
    state['emit'] += k * (emit - state['emit'])
    c = op('/project1/emotion/orb_color_smooth')

    scriptOp.clear()
    scriptOp.numSamples = 1
    for chan, v in (('open', state['open']), ('light', state['light']), ('emit', state['emit']),
                    ('kick', kick), ('calibrate', float(calibrate)),
                    ('r', c['r'].eval()), ('g', c['g'].eval()), ('b', c['b'].eval())):
        scriptOp.appendChan(chan)[0] = v
    return
''' % dict(states=STATES, rate=SERVO_RATE)
drive_code = place(base.create(textDAT, 'drive_code'), 0, 0)
drive_code.text = DRIVE_CODE
drive = place(base.create(scriptCHOP, 'drive'), 200, 0)
drive.par.callbacks = drive_code
D = "op('%s')" % drive.path
P = "parent()"     # the alignment parameters (expressions inside /project1/mapping)

# --- the flower: one shader draws the shape, the water ripples and the glowing edge ---------
FLOWER_GLSL = '''
uniform vec4 uCentre;   // centre x, centre y, squash, rotate (radians)
uniform vec4 uPetal;    // length, width / length, tip shape, petals
uniform vec4 uLook;     // time, kick, light, calibrate
uniform vec4 uColour;   // r g b, cut margin
uniform vec4 uMix;      // water, veins, edge glow, brightness
uniform vec4 uMore;     // second ring size (0 = none), fill (1 = no petals: light fills the whole shape), open
uniform vec4 uLenA, uLenB, uLenC;   // each petal: length x (petals 0-3, 4-7, 8-11)
uniform vec4 uAngA, uAngB, uAngC;   // turn (radians)
uniform vec4 uWidA, uWidB, uWidC;   // width x
out vec4 fragColor;
const float PI = 3.14159265;

float pick(vec4 a, vec4 b, vec4 c, int j) {
    j = j - int(uPetal.w) * int(floor(float(j) / uPetal.w));   // wrap around the flower
    if (j < 4) return a[j];
    if (j < 8) return b[j - 4];
    return c[j - 8];
}
float lenOf(int j) { return pick(uLenA, uLenB, uLenC, j); }
float angOf(int j) { return pick(uAngA, uAngB, uAngC, j); }
float widOf(int j) { return pick(uWidA, uWidB, uWidC, j); }

// petal j of a ring: direction, length, width (the inner ring sits between two outer petals)
vec3 petal(int j, float L, bool innerRing) {
    float stepA = 2.0 * PI / uPetal.w;
    float a = uCentre.w + float(j) * stepA + angOf(j);
    float len = lenOf(j), wid = widOf(j);
    if (innerRing) {
        a = 0.5 * (a + uCentre.w + float(j + 1) * stepA + angOf(j + 1));
        len = 0.5 * (len + lenOf(j + 1));
        wid = 0.5 * (wid + widOf(j + 1));
    }
    return vec3(a, L * len, uPetal.y * wid);
}

// one ring of petals. d = position from the centre (tilt undone), L = petal length.
// Returns: x = signed distance to the nearest petal outline (< 0 inside), y = along that petal
// 0 base .. 1 tip, z = across -1 .. 1
vec3 ring(vec2 d, float L, bool innerRing) {
    vec3 best = vec3(1e3, 0.0, 0.0);
    for (int j = 0; j < 12; j++) {
        if (j >= int(uPetal.w)) break;
        vec3 pt = petal(j, L, innerRing);
        float s = d.x * cos(pt.x) + d.y * sin(pt.x);
        float t = -d.x * sin(pt.x) + d.y * cos(pt.x);
        float u = clamp(s / pt.y, 0.0, 1.0);
        // lotus petal: narrow at the base, widest a bit below the middle, pointed tip
        float w = pt.z * pt.y * 0.5 * pow(max(sin(PI * pow(u, uPetal.z)), 0.0), 0.8);   // (sin(pi) can be -0.0000001)
        float dist = max(abs(t) - w, max(-s, s - pt.y));
        if (dist < best.x) best = vec3(dist, u, t / max(w, 1e-4));
    }
    return best;
}

// moving light on the bottom of a pool (a sum of warped waves)
float caustic(vec2 p, float t) {
    vec2 i = p;
    float c = 1.0;
    for (int n = 0; n < 5; n++) {
        float tt = t * (1.0 - 3.5 / float(n + 1));
        i = p + vec2(cos(tt - i.x) + sin(tt + i.y), sin(tt - i.y) + cos(tt + i.x));
        c += 1.0 / length(vec2(p.x / (sin(i.x + tt) / 0.005), p.y / (cos(i.y + tt) / 0.005)));
    }
    c = 1.17 - pow(c / 5.0, 1.4);
    return clamp(pow(abs(c), 8.0), 0.0, 1.0);
}

void main() {
    vec2 res = uTDOutputInfo.res.zw;
    vec2 p = vec2((vUV.s * 2.0 - 1.0) * res.x / res.y, vUV.t * 2.0 - 1.0);
    vec2 d = p - uCentre.xy;
    d.y /= uCentre.z;                       // undo the projector's tilt (circle seen as an ellipse)
    float L = uPetal.x;
    float px = 2.0 / res.y;                 // one pixel in picture units
    vec3 outer = ring(d, L, false);
    vec3 inner = ring(d, L * uMore.x, true);
    if (uMore.x < 0.05) inner.x = 1.0;
    float heart = length(d) - 0.12 * L;     // the middle of the flower
    float dist = min(min(outer.x, inner.x), heart);
    float inside = 1.0 - smoothstep(-1.5 * px, 1.0 * px, dist);
    // the screen fades out softly towards the flower (no hard dark frame around it)
    float cut = 1.0 - smoothstep(-2.0 * px, uColour.w, dist);
    float t = uLook.x;
    float kick = uLook.y;

    if (uMore.y > 0.5) {                    // fill: the Kantan shape you drew IS the flower
        vec2 q = vUV.st * 2.0 - 1.0;
        if (uLook.w > 0.5) {                // calibrate: faint fill + grid, so the shape's coverage shows
            vec2 g = abs(fract(vUV.st * 4.0 + 0.5) - 0.5);
            float grid = 1.0 - smoothstep(0.004, 0.012, min(g.x, g.y));
            fragColor = TDOutputSwizzle(vec4(vec3(max(0.25, 0.8 * grid)), 1.0));
            return;
        }
        float open = uMore.z;
        float water = caustic(q * 2.5 - 250.0, t * 0.45);
        // slow rings spreading from the middle, pushed by the kick
        float rings = pow(0.5 + 0.5 * sin(length(q) * 9.0 - t * 1.2 - kick * 3.0), 4.0);
        float centre = exp(-dot(q, q) * 2.0);
        vec3 base = uColour.rgb;
        vec3 light = mix(uColour.rgb, vec3(1.0), 0.55);
        vec3 col = base * (0.15 + 0.15 * centre)
                 + light * (uMix.x * water * (0.9 + 0.8 * kick) + 0.2 * uMix.y * rings + 0.35 * centre);
        col *= 0.6 * uLook.z * uMix.w * (0.75 + 0.25 * open);   // brighter as the petals open (0.5: a big shape blows out otherwise)
        fragColor = TDOutputSwizzle(vec4(col, 1.0));
        return;
    }

    if (uLook.w > 0.5) {                    // calibrate: outline, centre cross, faint fill
        float line = 1.0 - smoothstep(px, 2.5 * px, abs(dist));
        vec2 q = p - uCentre.xy;
        float cross = (1.0 - smoothstep(px, 2.0 * px, min(abs(q.x), abs(q.y)))) * step(length(q), 0.06);
        float v = max(max(line, cross), 0.15 * inside);
        vec2 e = min(vUV.st, 1.0 - vUV.st);   // the picture's own edge (where Kantan's shape ends)
        v = max(v, 0.5 * (1.0 - smoothstep(0.004, 0.008, min(e.x, e.y))));
        fragColor = TDOutputSwizzle(vec4(vec3(v), cut));
        return;
    }

    // which petal this pixel shows: the inner ring lies on top of the outer one
    bool onInner = inner.x < 0.0;
    vec3 pet = onInner ? inner : outer;
    float u = pet.y, side = pet.z;
    // petal body: dim at the base, light gathers towards the tip, darker along the sides
    float body = (0.08 + 0.32 * smoothstep(0.0, 0.9, u)) * (1.0 - 0.45 * side * side);
    // a faint midrib and fine veins fanning out to the tip
    float rib = exp(-pow(side / 0.07, 2.0)) * smoothstep(0.05, 0.4, u) * (1.0 - u);
    float veins = pow(0.5 + 0.5 * cos(side * 9.0 * (0.4 + u)), 6.0) * smoothstep(0.1, 0.6, u) * 0.5;
    // water light drifting over the whole flower, a little stronger on the kick
    float water = caustic(d / max(L, 1e-3) * 2.5 - 250.0, t * 0.45);
    float glowRim = exp(-pow(dist / (1.6 * px), 2.0));                  // thin bright outline
    float halo = exp(-max(dist, 0.0) / (10.0 * px)) * (1.0 - inside);  // soft light just outside
    float centre = exp(-pow(length(d) / (0.14 * L), 2.0));
    float layer = onInner ? 1.15 : 1.0;

    vec3 base = uColour.rgb;
    vec3 light = mix(uColour.rgb, vec3(1.0), 0.55);
    vec3 col = inside * layer * (base * body + light * (uMix.y * (0.35 * rib + veins * 0.25))
                                  + light * uMix.x * water * (0.9 + 0.8 * kick)
                                  + light * 0.6 * centre)
             + light * uMix.z * (glowRim + 0.25 * halo);
    col *= uLook.z * uMix.w;
    fragColor = TDOutputSwizzle(vec4(col, cut));
}
'''
flower_glsl = place(base.create(textDAT, 'flower_glsl'), 0, -200)
flower_glsl.text = FLOWER_GLSL
flower = place(base.create(glslTOP, 'flower'), 200, -200)
flower.par.pixeldat = flower_glsl
flower.par.outputresolution = 'custom'
flower.par.resolutionw, flower.par.resolutionh = TEX, TEX
flower.par.format = 'rgba16float'
SIZE = "%r * (%s.par.Closedsize + (1 - %s.par.Closedsize) * %s['open'])" % (FILL, P, P, D)
WIDTH = "(%s.par.Widthclosed + (%s.par.Widthopen - %s.par.Widthclosed) * %s['open'])" % (P, P, P, D)
UNIFORMS = [
    ('uCentre', ("0", "0", "1", "math.radians(%s.par.Rotate)" % P)),   # (Kantan places it)
    ('uPetal', (SIZE, WIDTH, "%s.par.Tip" % P, "%s.par.Petals" % P)),
    ('uLook', ("absTime.seconds", "%s['kick']" % D, "%s['light']" % D, "%s['calibrate']" % D)),
    ('uColour', ("%s['r']" % D, "%s['g']" % D, "%s['b']" % D, "%s.par.Cutmargin" % P)),
    ('uMix', ("%s.par.Water" % P, "%s.par.Veins" % P, "%s.par.Edge" % P, "%s.par.Brightness" % P)),
    ('uMore', ("%s.par.Layer" % P, "float(%s.par.Fill)" % P, "%s['open']" % D, "0")),
]
PT = "op('%s')" % petal_table.path
for key, col, conv in (('Len', 'len', '%s'), ('Ang', 'ang', 'math.radians(%s)'), ('Wid', 'wid', '%s')):
    for g, letter in enumerate('ABC'):
        UNIFORMS.append(('u%s%s' % (key, letter),
                         tuple(conv % ("float(%s[%d, '%s'].val)" % (PT, 1 + 4 * g + k, col)) for k in range(4))))
flower.seq.vec.numBlocks = len(UNIFORMS)
for i, (name, exprs) in enumerate(UNIFORMS):
    setattr(flower.par, 'vec%dname' % i, name)
    for axis, e in zip('xyzw', exprs):
        getattr(flower.par, 'vec%dvalue%s' % (i, axis)).expr = e

# --- particles that leave the flower's edge (numpy, drawn as soft dots) -------------------
PART_CODE = '''
import math
import numpy as np
W, H = %(pw)d, %(ph)d
ASPECT = %(aspect)r
FILL = %(fill)r
MAX, RATE = %(max)d, %(rate)r
LIFE, SPEED, SWIRL, KICK = %(life)r, %(speed)r, %(swirl)r, %(kick)r
rng = np.random.default_rng()
state = {'pos': np.zeros((0, 2)), 'vel': np.zeros((0, 2)), 'age': np.zeros(0), 'life': np.zeros(0),
         't': None, 'carry': 0.0}

def onSetupParameters(scriptOp):
    return

def onPulse(par):
    return

def onCook(scriptOp):
    m = parent()
    d = op('drive')
    now = absTime.seconds
    dt = 0 if state['t'] is None else min(0.05, max(0.0, now - state['t']))
    state['t'] = now
    pos, vel, age, life = state['pos'], state['vel'], state['age'], state['life']

    o = d['open'].eval()
    size = FILL * (m.par.Closedsize.eval() + (1 - m.par.Closedsize.eval()) * o)
    width = m.par.Widthclosed.eval() + (m.par.Widthopen.eval() - m.par.Widthclosed.eval()) * o
    cx, cy, squash = 0.0, 0.0, 1.0     # the flower sits in the middle of its square picture
    rot, petals, tip = math.radians(m.par.Rotate.eval()), m.par.Petals.eval(), m.par.Tip.eval()
    kick = d['kick'].eval()

    # new particles on the edge, moving outwards
    state['carry'] += RATE * d['emit'].eval() * m.par.Particles.eval() * (1 + KICK * kick) * dt
    n = min(int(state['carry']), MAX - len(age))
    state['carry'] -= int(state['carry'])
    if n > 0:
        # a point on a petal's outline (same petal shape as the shader), more towards the tips
        t = op('petals')
        each = np.array([[float(t[i, c].val) for c in range(3)] for i in range(1, petals + 1)])
        k = rng.integers(0, petals, n)
        plen, pang, pwid = size * each[k, 0], np.radians(each[k, 1]), width * each[k, 2]
        u = 1 - rng.random(n) ** 2 * 0.85
        w = pwid * plen * 0.5 * np.maximum(np.sin(math.pi * u ** tip), 0) ** 0.8
        side = rng.choice([-1.0, 1.0], n)
        ls, lt = u * plen, side * w
        a = rot + k * 2 * math.pi / petals + pang
        ca, sa = np.cos(a), np.sin(a)
        x, y = ls * ca - lt * sa, ls * sa + lt * ca
        new_pos = np.stack([cx + x, cy + y * squash], 1)
        ox, oy = ls * ca - 2.5 * lt * sa, ls * sa + 2.5 * lt * ca   # outwards, and away from the petal
        out = np.stack([ox, oy * squash], 1)
        out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-6
        speed = rng.uniform(*SPEED, n) * (1 + KICK * kick)
        pos = np.concatenate([pos, new_pos])
        vel = np.concatenate([vel, out * speed[:, None]])
        age = np.concatenate([age, np.zeros(n)])
        life = np.concatenate([life, rng.uniform(*LIFE, n)])

    # drift: a slow swirling flow, a little drag
    if len(age):
        # curl of a moving wave pattern: small local eddies, no overall wind
        px, py = pos[:, 0] * 4.0 + now * 0.3, pos[:, 1] * 4.0 - now * 0.23
        flow = np.stack([np.sin(px) * np.cos(py), -np.cos(px) * np.sin(py)], 1)
        rel = pos - (cx, cy)                          # and a slow turn around the flower
        spin = np.stack([-rel[:, 1], rel[:, 0]], 1) / (np.linalg.norm(rel, axis=1, keepdims=True) + 0.1)
        vel += (flow + 0.3 * spin) * SWIRL * dt
        vel *= 1 - 0.25 * dt
        pos += vel * dt
        age += dt
        keep = (age < life) & (np.abs(pos[:, 0]) < ASPECT + 0.1) & (np.abs(pos[:, 1]) < 1.1)
        pos, vel, age, life = pos[keep], vel[keep], age[keep], life[keep]
    state.update(pos=pos, vel=vel, age=age, life=life)

    # draw: each particle is a dot, bright when young, fading out; spread over 4 pixels (no stepping)
    img = np.zeros((H, W), np.float32)
    if len(age):
        x = (pos[:, 0] / ASPECT + 1) * 0.5 * W - 0.5
        y = (pos[:, 1] + 1) * 0.5 * H - 0.5       # TD rows go up, like the picture's y
        bright = np.minimum(1, age / 0.3) * (1 - age / life) ** 1.5
        # fade out before the picture's edge, so Kantan's shape edge never cuts a dot
        bright *= np.clip((1 - np.hypot(pos[:, 0], pos[:, 1])) / 0.3, 0, 1)
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = x - x0, y - y0
        for dx, dy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                            (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            xi, yi = x0 + dx, y0 + dy
            ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            np.add.at(img, (yi[ok], xi[ok]), (bright * wgt)[ok])
    out = np.empty((H, W, 4), np.float32)
    out[..., 0] = out[..., 1] = out[..., 2] = img
    out[..., 3] = 1
    scriptOp.copyNumpyArray(out)
    return
''' % dict(pw=PART_TEX, ph=PART_TEX, aspect=1.0, fill=FILL, max=PART_MAX, rate=PART_RATE, life=PART_LIFE,
           speed=PART_SPEED, swirl=PART_SWIRL, kick=PART_KICK)
part_code = place(base.create(textDAT, 'particles_code'), 0, -450)
part_code.text = PART_CODE
particles = place(base.create(scriptTOP, 'particles'), 200, -450)
particles.par.callbacks = part_code
part_big = place(base.create(fitTOP, 'particles_big'), 400, -450)
part_big.par.outputresolution = 'custom'
part_big.par.resolutionw, part_big.par.resolutionh = TEX, TEX
part_big.par.fit = 'fill'
part_big.par.inputfiltertype = 'linear'
part_big.par.format = 'rgba16float'
part_big.inputConnectors[0].connect(particles)
part_soft = place(base.create(blurTOP, 'particles_soft'), 600, -450)   # round, soft dots
part_soft.par.size = 3
part_soft.inputConnectors[0].connect(part_big)

tick = place(base.create(executeDAT, 'tick'), 200, 250)   # drive + particles move every frame
tick.text = ("def onFrameStart(frame):\n"
             "    op('%s').cook(force=True)\n"
             "    op('%s').cook(force=True)\n"
             "    return\n" % (drive.path, particles.path))
tick.par.framestart = True

# --- two layers, each with its own hand warp (TouchDesigner's Stoner) --------------------------
#   flower layer: the petals + the particles leaving them (they move together, so the particles
#                 always leave the real edge); its alpha = where the wall picture is cut away
#   wall layer:   the emotion screen (lines, ball particles, words)
# Each Stoner: drag corners / edge points / grid points. They are saved in the project (Cmd+S) and
# to mapping_stoner_<layer>.tox whenever this script rebuilds.
LAYER_GLSL = """
uniform vec4 uParts;    // r g b (emotion colour), particle brightness
uniform vec4 uMode;     // calibrate
out vec4 fragColor;
void main() {
    vec4 flower = texture(sTD2DInputs[0], vUV.st);
    float parts = texture(sTD2DInputs[1], vUV.st).r;
    vec3 tint = mix(uParts.rgb, vec3(1.0), 0.45);
    vec3 col = flower.rgb + (uMode.x < 0.5 && uMode.y < 0.5 ? tint * parts * uParts.w : vec3(0.0));
    fragColor = TDOutputSwizzle(vec4(col, flower.a));
}
"""
layer_glsl = place(base.create(textDAT, 'flower_layer_glsl'), 600, -100)
layer_glsl.text = LAYER_GLSL
flower_layer = place(base.create(glslTOP, 'flower_layer'), 800, -300)
flower_layer.par.pixeldat = layer_glsl
flower_layer.par.outputresolution = 'custom'
flower_layer.par.resolutionw, flower_layer.par.resolutionh = TEX, TEX
flower_layer.par.format = 'rgba16float'
flower.outputConnectors[0].connect(flower_layer.inputConnectors[0])
part_soft.outputConnectors[0].connect(flower_layer.inputConnectors[1])
flower_layer.seq.vec.numBlocks = 2
flower_layer.par.vec0name = 'uParts'
for axis, e in zip('xyzw', ("%s['r']" % D, "%s['g']" % D, "%s['b']" % D,
                            "%s['light'] * 1.6 * %s.par.Brightness" % (D, P))):
    getattr(flower_layer.par, 'vec0value%s' % axis).expr = e
flower_layer.par.vec1name = 'uMode'
flower_layer.par.vec1valuex.expr = "%s['calibrate']" % D
flower_layer.par.vec1valuey.expr = "float(%s.par.Fill)" % P
screen_in = place(base.create(selectTOP, 'screen'), 800, 50)
screen_in.par.top = build_wall_source(base).path


def build_wall_source(base):
    """The wall: words + silhouette + hand lights (all particles come from the flower), or with
    Showball on the whole emotion screen (line ball + its particles too)."""
    parts = []
    for i, name in enumerate(('words', 'silhouette_trail', 'hand_trail')):
        sel = place(base.create(selectTOP, 'wall_' + name), 400, 300 + 120 * i)
        sel.par.top = '/project1/emotion/' + name
        parts.append(sel)
    wall_min = place(base.create(compositeTOP, 'wall_no_ball'), 600, 300)
    wall_min.par.operand = 'add'
    wall_min.par.outputresolution = 'custom'
    wall_min.par.resolutionw, wall_min.par.resolutionh = W, H
    for top in parts:
        top.outputConnectors[0].connect(wall_min)
    full = place(base.create(selectTOP, 'wall_full'), 400, 660)
    full.par.top = '/project1/emotion/display'
    pick = place(base.create(switchTOP, 'wall_source'), 800, 300)
    wall_min.outputConnectors[0].connect(pick.inputConnectors[0])
    full.outputConnectors[0].connect(pick.inputConnectors[1])
    pick.par.index.expr = 'int(parent().par.Showball)'
    return pick


def warp(name, src, x, y):
    """A Stoner for one layer: returns the warped picture."""
    path = os.path.join(CODE_DIR, 'mapping_stoner_%s.tox' % name)
    if not os.path.exists(path) and name == 'flower' and os.path.exists(STONER_FILE):
        path = STONER_FILE                       # the single warp from before: it was for the flower
    box = base.loadTox(path if os.path.exists(path) else app.samplesFolder + '/Palette/Mapping/stoner.tox')
    box.name = 'stoner_' + name
    place(box, x, y)
    st = box.op('stoner')                        # the palette file is a wrapper: the real one is inside
    source = box.op('source') or box.create(selectTOP, 'source')   # (a wire can't cross levels)
    source.par.top = src.path
    source.nodeX, source.nodeY = st.nodeX - 200, st.nodeY
    source.outputConnectors[0].connect(st.inputConnectors[0])
    got = place(base.create(selectTOP, name + '_warped'), x + 200, y)
    got.par.top = st.op('out1')
    return got


# the flower goes onto the real flower with Kantan Mapper (draw a shape, fill it with flower_layer)
kantan_box = base.loadTox(KANTAN_FILE if os.path.exists(KANTAN_FILE)
                          else app.samplesFolder + '/Palette/Mapping/kantanMapper.tox')
kantan_box.name = 'kantan'
place(kantan_box, 1000, -300)
kantan = kantan_box.op('kantanMapper')          # the palette file is a wrapper: the real one is inside
flower_warped = place(base.create(selectTOP, 'flower_mapped'), 1200, -300)
flower_warped.par.top = kantan.op('out1')
wall_warped = warp('wall', screen_in, 1000, 50)

# --- Fill mode: particles leave the edge of the shape you drew in Kantan, out onto the wall -----
# The shape is only known on screen, so: Kantan's picture -> small mask -> its edge -> particles
# there, moving outwards (screen space, half size, smoothed up like the others).
EDGE_CODE = """
import math
import numpy as np
W, H = %(w)d, %(h)d             # particle picture (full screen size: crisp dots)
ASPECT = %(aspect)r
MAX, RATE = %(max)d, %(rate)r
LIFE, SPEED, SWIRL, KICK = %(life)r, %(speed)r, %(swirl)r, %(kick)r
rng = np.random.default_rng()
state = {'pos': np.zeros((0, 2)), 'vel': np.zeros((0, 2)), 'age': np.zeros(0), 'life': np.zeros(0),
         't': None, 'carry': 0.0}

def onSetupParameters(scriptOp):
    return

def onPulse(par):
    return

def onCook(scriptOp):
    m = parent()
    d = op('drive')
    now = absTime.seconds
    dt = 0 if state['t'] is None else min(0.05, max(0.0, now - state['t']))
    state['t'] = now
    pos, vel, age, life = state['pos'], state['vel'], state['age'], state['life']
    on = m.par.Fill.eval() and not d['calibrate'].eval()
    kick = d['kick'].eval()

    state['carry'] += RATE * d['emit'].eval() * m.par.Particles.eval() * (1 + KICK * kick) * dt * on
    n = min(int(state['carry']), MAX - len(age))
    state['carry'] -= int(state['carry'])
    if n > 0:
        mask = op('shape_mask').numpyArray()[:, :, 3]          # rows go up, like y
        inside = mask > 0.5
        edge = inside & ~(np.roll(inside, 1, 0) & np.roll(inside, -1, 0) &
                          np.roll(inside, 1, 1) & np.roll(inside, -1, 1))
        ys, xs = np.nonzero(edge)
        if len(xs):
            pick = rng.integers(0, len(xs), n)
            mh, mw = mask.shape
            gy, gx = np.gradient(mask)                         # points into the shape
            nx, ny = -gx[ys[pick], xs[pick]] / ASPECT, -gy[ys[pick], xs[pick]]
            norm = np.hypot(nx, ny) + 1e-6
            out = np.stack([nx / norm, ny / norm], 1)
            jitter = rng.random((n, 2)) - 0.5
            new_pos = np.stack([((xs[pick] + 0.5 + jitter[:, 0]) / mw * 2 - 1) * ASPECT,
                                (ys[pick] + 0.5 + jitter[:, 1]) / mh * 2 - 1], 1)
            speed = rng.uniform(*SPEED, n) * (1 + KICK * kick)
            pos = np.concatenate([pos, new_pos])
            vel = np.concatenate([vel, out * speed[:, None]])
            age = np.concatenate([age, np.zeros(n)])
            life = np.concatenate([life, rng.uniform(*LIFE, n)])

    if len(age):
        px, py = pos[:, 0] * 4.0 + now * 0.3, pos[:, 1] * 4.0 - now * 0.23
        flow = np.stack([np.sin(px) * np.cos(py), -np.cos(px) * np.sin(py)], 1)   # small eddies
        vel += flow * SWIRL * dt
        vel *= 1 - 0.25 * dt
        pos += vel * dt
        age += dt
        keep = (age < life) & (np.abs(pos[:, 0]) < ASPECT + 0.1) & (np.abs(pos[:, 1]) < 1.1)
        pos, vel, age, life = pos[keep], vel[keep], age[keep], life[keep]
    state.update(pos=pos, vel=vel, age=age, life=life)

    img = np.zeros((H, W), np.float32)
    if len(age):
        x = (pos[:, 0] / ASPECT + 1) * 0.5 * W - 0.5
        y = (pos[:, 1] + 1) * 0.5 * H - 0.5
        bright = np.minimum(1, age / 0.3) * (1 - age / life) ** 1.5
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = x - x0, y - y0
        for dx, dy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                            (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            xi, yi = x0 + dx, y0 + dy
            ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            np.add.at(img, (yi[ok], xi[ok]), (bright * wgt)[ok])
    # 8-bit RGBA: a quarter of the bytes of float to copy every frame (one channel isn't accepted)
    out_img = np.empty((H, W, 4), np.uint8)
    out_img[..., 0] = out_img[..., 1] = out_img[..., 2] = np.clip(img * 255, 0, 255).astype(np.uint8)
    out_img[..., 3] = 255
    scriptOp.copyNumpyArray(out_img)
    return
""" % dict(w=W, h=H, aspect=W / H, max=EDGE_MAX, rate=EDGE_RATE, life=PART_LIFE,
           speed=PART_SPEED, swirl=PART_SWIRL, kick=PART_KICK)


def build_edge_particles(base, flower_warped):
    """Kantan's shape -> mask -> particles from its edge. Returns the soft particle picture."""
    mask = place(base.create(fitTOP, 'shape_mask'), 1200, -500)   # small: read on the CPU every frame
    mask.par.outputresolution = 'custom'
    mask.par.resolutionw, mask.par.resolutionh = 192, 108
    mask.par.fit = 'fill'
    mask.inputConnectors[0].connect(flower_warped)
    code = place(base.create(textDAT, 'edge_particles_code'), 1200, -650)
    code.text = EDGE_CODE
    parts = place(base.create(scriptTOP, 'edge_particles'), 1400, -650)
    parts.par.callbacks = code
    big = place(base.create(fitTOP, 'edge_particles_big'), 1600, -650)
    big.par.outputresolution = 'custom'
    big.par.resolutionw, big.par.resolutionh = W, H
    big.par.fit = 'fill'
    big.par.inputfiltertype = 'linear'
    big.par.format = 'rgba16float'
    big.inputConnectors[0].connect(parts)
    soft = place(base.create(blurTOP, 'edge_particles_soft'), 1800, -650)
    soft.par.size = EDGE_SOFT
    soft.inputConnectors[0].connect(big)
    tick = base.op('tick')
    if tick is not None and parts.path not in tick.text:
        tick.text = tick.text.replace("    return\n", "    op('%s').cook(force=True)\n    return\n" % parts.path)
    return soft


edge_parts = build_edge_particles(base, flower_warped)

COMBINE_GLSL = """
uniform vec4 uMode;     // calibrate
uniform vec4 uParts;    // r g b (emotion colour), particle brightness
out vec4 fragColor;
void main() {
    vec4 wall = texture(sTD2DInputs[0], vUV.st);
    vec4 flower = texture(sTD2DInputs[1], vUV.st);
    float parts = texture(sTD2DInputs[2], vUV.st).r;
    vec3 col = flower.rgb;
    if (uMode.x < 0.5) {                       // (calibrate: the outline only)
        col += wall.rgb * (1.0 - flower.a);    // no lines / words on the petals
        col += mix(uParts.rgb, vec3(1.0), 0.45) * parts * uParts.w * (1.0 - flower.a);
    }
    fragColor = TDOutputSwizzle(vec4(col, 1.0));
}
"""
combine_glsl = place(base.create(textDAT, 'combine_glsl'), 1200, -100)
combine_glsl.text = COMBINE_GLSL
combine = place(base.create(glslTOP, 'combine'), 1400, -150)
combine.par.pixeldat = combine_glsl
combine.par.outputresolution = 'custom'
combine.par.resolutionw, combine.par.resolutionh = W, H
wall_warped.outputConnectors[0].connect(combine.inputConnectors[0])
flower_warped.outputConnectors[0].connect(combine.inputConnectors[1])
edge_parts.outputConnectors[0].connect(combine.inputConnectors[2])
combine.seq.vec.numBlocks = 2
combine.par.vec0name = 'uMode'
combine.par.vec0valuex.expr = "%s['calibrate']" % D
combine.par.vec1name = 'uParts'
for axis, e in zip('xyzw', ("%s['r']" % D, "%s['g']" % D, "%s['b']" % D,
                            "%r * (0.6 + %s['light']) * %s.par.Brightness" % (EDGE_GAIN, D, P))):
    getattr(combine.par, 'vec1value%s' % axis).expr = e
out = place(base.create(nullTOP, 'out'), 1600, -150)
out.inputConnectors[0].connect(combine)

window = emotion.op('window')
if window is not None:
    window.par.winop = out.path      # the projector shows the mapped picture

try:
    ui.panes.current.owner = base
except Exception:
    pass


def report():
    errors = [o.path + ': ' + o.errors() for o in base.findChildren() if o.errors()]
    print('mapping ready:', out.path, '%dx%d' % (out.width, out.height), '| Pi', pi_ip,
          '| alignment', 'from mapping_calib.json' if saved else 'defaults (not calibrated yet)')
    for e in errors:
        print('  ERROR', e)
    print('  select /project1/mapping -> Align page -> Calibrate on, to line the outline up with the flower')


run(report, delayFrames=20)
