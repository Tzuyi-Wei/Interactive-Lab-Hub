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
TINT = (0.25, 0.42, 0.50)   # the flower's colour in Fill mode (a calm blue); Emotionmix blends in the emotion
LOOK = dict(Brightness=1.0, Water=1.0, Veins=0.5, Edge=0.8, Particles=1.0, Cutmargin=0.03)

# per state: (flower light 0-1, particles leaving the flower 0-1)
STATES = {
    'idle':     (0.55, 0.35),   # a breathing glow with a few particles: something is there
    'greet':    (0.7, 0.35),
    'listen':   (0.55, 0.2),    # + the visitor's voice
    'process':  (0.5, 0.0),     # + a slow pulse; the particles are drawn back into the flower    # + a slow pulse while it "feels the words"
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
BURST = 2500                # particles thrown out at once when the bloom starts ("it has felt your words")
EMOTION_MIX = 0.5           # in bloom the flower turns this much towards the emotion colour
FLOWER_COLOURS = {          # that colour, per emotion (also the particles' / silhouette's tint)
    'happy': (1.0, 0.75, 0.4),     # warm gold
    'sad':   (0.45, 0.6, 1.0),     # soft blue (the little flowers bring the warmth)
    'angry': (0.4, 0.8, 0.85),     # calm teal: to settle down
    'bored': (0.85, 0.7, 1.0),     # light lilac (the particles are colourful)
    'none':  (0.6, 0.75, 0.85),
}
# particles from the edge of the Kantan shape (Fill mode)
EDGE_MAX = 8000
EDGE_RATE = 1500            # a second at full flow
EDGE_SOFT = 1.5             # blur in pixels (low = crisp dots)
EDGE_GAIN = 4.5             # brightness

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
look_page.appendRGB('Tint', label='Flower colour (Fill)')
for c, v in zip('rgb', saved.get('Tint', TINT)):
    getattr(base.par, 'Tint' + c).val = v
look_page.appendFloat('Emotionmix', label='Emotion colour in bloom (0 = always Tint)')
base.par.Emotionmix = saved.get('Emotionmix', EMOTION_MIX)
for name in LOOK:
    look_page.appendFloat(name)
for name, value in list(ALIGN.items()) + list(LOOK.items()):
    p = getattr(base.par, name)
    p.normMin, p.normMax = RANGES[name]
    p.val = saved.get(name, value)
base.par.Testopen.normMin, base.par.Testopen.normMax = 0, 1

save_dat = place(base.create(parameterexecuteDAT, 'save_alignment'), 0, 400)
save_dat.par.op = base.path
save_dat.par.pars = ' '.join(list(ALIGN) + list(LOOK) + ['Fill', 'Showball', 'Tintr', 'Tintg', 'Tintb', 'Emotionmix'])
save_dat.par.valuechange = True
save_dat.text = '''import json
def onValueChange(par, prev):
    o = par.owner
    data = {p.name: p.eval() for p in o.customPars if p.name in %r + ['Fill', 'Showball', 'Emotionmix']}
    data['Tint'] = [o.par.Tintr.eval(), o.par.Tintg.eval(), o.par.Tintb.eval()]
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
FLOWER_COLOURS = %(colours)r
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
    slow = min(1.0, dt * 0.7)            # ~1.5 s: the colour turns slowly
    state['bloom'] = state.get('bloom', 0.0) + slow * ((name in ('bloom', 'farewell')) - state.get('bloom', 0.0))
    state['absorb'] = state.get('absorb', 0.0) + k * ((name == 'process') - state.get('absorb', 0.0))
    # each emotion's scene (bloom + farewell), faded in / out over ~1.5 s; bloomt = seconds into the bloom
    feeling = status['emotion', 1].val
    showing = name in ('bloom', 'farewell')
    for e in ('happy', 'sad', 'angry', 'bored'):
        key = 'w_' + e
        state[key] = state.get(key, 0.0) + slow * ((showing and feeling == e) - state.get(key, 0.0))
        if state[key] < 1e-4:           # (a fading value must reach 0: a denormal tiny one became inf on the GPU)
            state[key] = 0.0
    if name == 'bloom' and state.get('was') != 'bloom':
        state['bloom_t0'] = now
    state['was'] = name
    bloomt = now - state.get('bloom_t0', now) if showing else 0.0
    # the flower's colour per emotion (its own palette: angry is calmed, not made redder)
    goal = FLOWER_COLOURS.get(feeling, FLOWER_COLOURS['none'])
    if feeling == 'angry' and showing:            # red first, calming through violet to blue
        calm = 3.0 * min(1.0, max(0.0, (bloomt - 4.0) / 24.0))       # rose red -> plum -> violet -> blue
        steps = ((0.95, 0.38, 0.36), (0.82, 0.40, 0.62), (0.62, 0.48, 0.95), (0.35, 0.65, 1.0))
        n = min(2, int(calm))
        goal = [a + (b - a) * (calm - n) for a, b in zip(steps[n], steps[n + 1])]
    col = state.setdefault('col', list(goal))
    for i in range(3):
        col[i] += slow * (goal[i] - col[i])

    scriptOp.clear()
    scriptOp.numSamples = 1
    for chan, v in (('open', state['open']), ('light', state['light']), ('emit', state['emit']),
                    ('kick', kick), ('calibrate', float(calibrate)),
                    ('bloomness', state['bloom']), ('absorb', state['absorb']), ('bloomt', bloomt),
                    ('w_happy', state['w_happy']), ('w_sad', state['w_sad']),
                    ('w_angry', state['w_angry']), ('w_bored', state['w_bored']),
                    ('r', col[0]), ('g', col[1]), ('b', col[2])):
        # every fading value must reach a real 0: a denormal tiny one reads as inf and blacks out the picture
        scriptOp.appendChan(chan)[0] = v if math.isfinite(v) and abs(v) > 1e-4 else 0.0
    return
''' % dict(states=STATES, rate=SERVO_RATE, colours=FLOWER_COLOURS)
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
uniform vec4 uTint;     // Fill colour rgb, how much of the emotion colour is mixed in
uniform vec4 uFeel;     // angry weight, bored weight, seconds into the bloom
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

// the anger leaving: muted rose red -> plum -> violet -> calm blue (c = 0 .. 1)
vec3 calming(float c) {
    vec3 a = mix(vec3(0.60, 0.27, 0.27), vec3(0.54, 0.27, 0.42), smoothstep(0.0, 0.38, c));
    a = mix(a, vec3(0.38, 0.28, 0.62), smoothstep(0.25, 0.68, c));
    return mix(a, vec3(0.17, 0.42, 0.70), smoothstep(0.55, 1.0, c));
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
        // a solid, calm colour; the water light flows over it in a paler shade
        vec3 base = mix(uTint.rgb, uColour.rgb, uTint.w);
        float angry = clamp(uFeel.x, 0.0, 1.0), bored = clamp(uFeel.y, 0.0, 1.0), r = length(q);
        if (angry > 0.001) {
            // the anger: rose red that turns violet, then blue; the middle is always a little ahead
            float calm = clamp(1.28 * clamp((uFeel.z - 3.0) / 27.0, 0.0, 1.0) - 0.20 * r, 0.0, 1.0);
            float wave = 0.5 + 0.5 * cos(r * 6.0 - t * 1.3);        // soft rings carry the next colour outwards
            calm = clamp(calm + 0.10 * wave * smoothstep(3.0, 12.0, uFeel.z), 0.0, 1.0);
            float pulse = 1.0 + 0.10 * sin(t * 4.0) * (1.0 - smoothstep(3.0, 12.0, uFeel.z));
            base = mix(base, calming(calm) * pulse, angry);
        }
        if (bored > 0.001) {                // every colour at once (soft pastels), swirling around
            float h = atan(q.y, q.x) / 6.2831853 + r * 0.45 - t * 0.12 + 0.08 * sin(t * 0.9 + r * 5.0);
            vec3 rainbow = vec3(0.57, 0.48, 0.58) + vec3(0.17, 0.13, 0.16) * cos(6.2831853 * (h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)));
            base = mix(base, rainbow * (1.0 + 0.2 * kick), bored);
        }
        vec3 light = mix(base, vec3(1.0), 0.5);
        vec3 col = base * (0.9 + 0.2 * centre)
                 + light * (0.45 * uMix.x * water * (0.8 + 0.8 * kick) + 0.12 * uMix.y * rings);
        col *= uMix.w * (0.45 + 0.55 * uLook.z) * (0.85 + 0.15 * open);   // breathes / pulses with the light, brighter as it opens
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
    ('uTint', ("%s.par.Tintr" % P, "%s.par.Tintg" % P, "%s.par.Tintb" % P,
               "%s.par.Emotionmix * %s['bloomness']" % (P, D))),     # emotion colour only in bloom
    ('uFeel', ("%s['w_angry']" % D, "%s['w_bored']" % D, "%s['bloomt']" % D, "0")),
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
             "    if not parent().par.Fill.eval():          # the old petal particles: only without Fill\n"
             "        op('%s').cook(force=True)\n"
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


# --- the four emotions' scenes on the wall (bloom + farewell) ----------------------------------
#   angry: slow calm ripples spreading from the flower (to settle down)
#   sad:   rain -> the ground is watered -> a row of thin warm little flowers grows and opens (hope)
#   happy: the visitor's silhouette glowing in warm light, an afterimage; the body moves the particles
#   bored: no silhouette: colourful particles, big and small, that bounce a little and flow with a waving hand
ENV_GLSL = """
uniform vec4 uW;        // weights: happy, sad, angry, bored (0-1, faded)
uniform vec4 uT;        // time, seconds into the bloom, kick, -
uniform vec4 uC;        // flower centre x, y (picture units), flower radius, -
uniform vec4 uTint;     // calm colour (the flower's Tint)
out vec4 fragColor;

float hash(float n) { return fract(sin(n * 127.1) * 43758.5453); }

// the anger leaving: muted rose red -> plum -> violet -> calm blue (c = 0 .. 1)
vec3 calming(float c) {
    vec3 a = mix(vec3(0.60, 0.27, 0.27), vec3(0.54, 0.27, 0.42), smoothstep(0.0, 0.38, c));
    a = mix(a, vec3(0.38, 0.28, 0.62), smoothstep(0.25, 0.68, c));
    return mix(a, vec3(0.17, 0.42, 0.70), smoothstep(0.55, 1.0, c));
}

// angry -> calm: wide, slow rings moving out from the flower, and now and then a drop elsewhere
float ripples(vec2 p, float t) {
    float r = length(p - uC.xy);
    float rings = pow(0.5 + 0.5 * cos(r * 7.0 - t * 0.9), 14.0);
    rings *= exp(-r * 0.7) * smoothstep(uC.z, uC.z + 0.25, r);
    float drops = 0.0;
    for (int i = 0; i < 3; i++) {
        float cyc = 7.0, k = floor((t + float(i) * 2.3) / cyc);
        float age = mod(t + float(i) * 2.3, cyc);
        vec2 c = vec2((hash(k * 3.1 + float(i)) * 2.0 - 1.0) * 1.5, hash(k * 5.7 + float(i)) * 1.6 - 0.8);
        float d = length(p - c) - age * 0.28;
        drops += exp(-d * d / 0.0004) * (1.0 - age / cyc);
    }
    return rings + 0.6 * drops;
}

// sad -> hope: rain, a watered ground glow, and a row of small warm flowers growing
vec3 rainAndFlowers(vec2 p, float t, float bt, float aspect) {
    vec3 col = vec3(0.0);
    float rain = smoothstep(0.0, 2.0, bt) * (1.0 - 0.75 * smoothstep(16.0, 28.0, bt));
    float colId = floor(p.x * 55.0);
    float h = hash(colId), h2 = hash(colId + 71.3);
    float xin = abs(fract(p.x * 55.0) - 0.5);
    float s = fract(p.y * 0.7 + t * (0.9 + 0.7 * h) + h * 13.0);
    float streak = pow(1.0 - s, 28.0) * smoothstep(0.18, 0.02, xin) * step(0.45, h2);
    col += vec3(0.55, 0.7, 0.9) * streak * rain * 0.8;
    float ground = -0.93;
    float wet = smoothstep(2.0, 14.0, bt);
    col += vec3(0.45, 0.32, 0.2) * exp(-pow((p.y - ground) / 0.012, 2.0)) * (0.25 + 0.6 * wet);
    // the flowers: one every ~0.11, check the nearest three stems
    float spacing = 0.11;
    float i0 = floor((p.x + aspect) / spacing);
    for (int j = -1; j <= 1; j++) {
        float i = i0 + float(j);
        float hi = hash(i * 1.7 + 3.0);
        float start = 6.0 + 12.0 * hash(i * 2.9 + 1.0);         // grows after the rain has watered it
        float g = smoothstep(start, start + 7.0, bt);
        if (g <= 0.0) continue;
        float H = (0.1 + 0.14 * hi) * g;
        float x0 = -aspect + (i + 0.5) * spacing + (hash(i * 4.1) - 0.5) * 0.05;
        float y = p.y - ground;
        float sway = 0.012 * sin(t * 1.1 + i) * (y / max(H, 1e-3)) * (y / max(H, 1e-3));
        float d = abs(p.x - x0 - sway);
        float stem = step(0.0, y) * step(y, H) * (1.0 - smoothstep(0.0012, 0.0035, d));
        col += vec3(0.45, 0.6, 0.3) * stem * 0.7;
        // the blossom: five round petals, warm colour, opens at the end of growing
        float open = smoothstep(0.8, 1.0, g);
        vec2 q = p - vec2(x0 + 0.012 * sin(t * 1.1 + i), ground + H);
        float rr = length(q), a = atan(q.y, q.x);
        float rad = (0.013 + 0.008 * hi) * open * (0.75 + 0.25 * cos(5.0 * a + i));
        float petals = 1.0 - smoothstep(rad - 0.002, rad + 0.002, rr);
        float k = hash(i * 9.3);
        vec3 warm = k < 0.33 ? vec3(1.0, 0.62, 0.3) : (k < 0.66 ? vec3(1.0, 0.82, 0.4) : vec3(1.0, 0.55, 0.55));
        col += warm * petals * (0.7 + 0.3 * sin(t * 2.0 + i));
        col += vec3(1.0, 0.9, 0.5) * (1.0 - smoothstep(0.0, 0.004 * open, rr)) * open;
    }
    return col;
}

void main() {
    vec2 res = uTDOutputInfo.res.zw;
    float aspect = res.x / res.y;
    vec2 p = vec2((vUV.s * 2.0 - 1.0) * aspect, vUV.t * 2.0 - 1.0);
    float t = uT.x, bt = uT.y;
    vec4 w = clamp(uW, 0.0, 1.0);
    vec3 col = vec3(0.0);
    if (w.z > 0.001)
    {
        float calm = clamp(1.4 * clamp((bt - 3.0) / 27.0, 0.0, 1.0) - 0.20 * length(p - uC.xy), 0.0, 1.0);
        col += calming(calm) * 1.7 * ripples(p, t) * 0.6 * w.z;
    }
    if (w.y > 0.001)
        col += rainAndFlowers(p, t, bt, aspect) * w.y;
    fragColor = TDOutputSwizzle(vec4(col, 1.0));
}
"""

SIL_GLSL = """
uniform vec4 uW;        // weights: happy, sad, angry, bored
uniform vec4 uT;        // time
uniform vec4 uWarm;     // happy colour
out vec4 fragColor;

// a glowing outline + a faint fill from the (soft) person mask
float person(vec2 uv, float fill) {
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return 0.0;
    float m = texture(sTD2DInputs[0], uv).r;
    return (1.0 - smoothstep(0.0, 0.12, abs(m - 0.45))) + fill * m;
}

void main() {
    vec2 uv = vUV.st;
    vec4 w = clamp(uW, 0.0, 1.0);
    vec3 col = vec3(0.0);
    if (w.x > 0.001)                                   // happy: one big silhouette
        col += mix(uWarm.rgb, vec3(1.0), 0.35) * person(uv, 0.12) * w.x;
    fragColor = TDOutputSwizzle(vec4(col, 1.0));
}
"""
SIL_KEEP = 0.93             # silhouette afterimage per frame


def build_scene(base):
    """The emotion scenes, returns (environment picture, silhouettes with afterimage)."""
    def glsl(name, code, x, y, inputs=()):
        dat = place(base.create(textDAT, name + '_glsl'), x, y + 120)
        dat.text = code
        top = place(base.create(glslTOP, name), x, y)
        top.par.pixeldat = dat
        top.par.outputresolution = 'custom'
        top.par.resolutionw, top.par.resolutionh = W, H
        top.par.format = 'rgba16float'
        for i, src in enumerate(inputs):
            src.outputConnectors[0].connect(top.inputConnectors[i])
        return top

    def uniforms(top, items):
        top.seq.vec.numBlocks = len(items)
        for i, (name, exprs) in enumerate(items):
            setattr(top.par, 'vec%dname' % i, name)
            for axis, e in zip('xyzw', exprs):
                getattr(top.par, 'vec%dvalue%s' % (i, axis)).expr = e

    Dd = "op('%s')" % base.op('drive').path
    WEIGHTS = tuple("%s['w_%s']" % (Dd, e) for e in ('happy', 'sad', 'angry', 'bored'))
    EDGE = "op('%s').module.state" % (base.path + '/edge_particles_code')
    env = glsl('scene_env', ENV_GLSL, 400, 900)
    uniforms(env, [('uW', WEIGHTS),
                   ('uT', ('absTime.seconds', "%s['bloomt']" % Dd, "%s['kick']" % Dd, '0')),
                   ('uC', ("%s.get('cx', 0.0)" % EDGE, "%s.get('cy', 0.0)" % EDGE, "%s.get('rad', 0.3)" % EDGE, '0')),
                   ('uTint', ('parent().par.Tintr', 'parent().par.Tintg', 'parent().par.Tintb', '0'))])
    mask = place(base.create(selectTOP, 'scene_person'), 200, 1100)
    mask.par.top = '/project1/emotion/silhouette_soft'
    sil = glsl('scene_people', SIL_GLSL, 400, 1100, [mask])
    uniforms(sil, [('uW', WEIGHTS), ('uT', ('absTime.seconds', '0', '0', '0')),
                   ('uWarm', ("%s['r']" % Dd, "%s['g']" % Dd, "%s['b']" % Dd, '0'))])
    # afterimage: max(this frame, last frame a bit dimmer)
    prev = place(base.create(feedbackTOP, 'scene_people_prev'), 600, 1250)
    prev.inputConnectors[0].connect(sil)
    fade = place(base.create(levelTOP, 'scene_people_fade'), 800, 1250)
    fade.par.brightness1 = SIL_KEEP
    fade.inputConnectors[0].connect(prev)
    trail = place(base.create(compositeTOP, 'scene_people_trail'), 800, 1100)
    trail.par.operand = 'maximum'
    trail.par.format = 'rgba16float'
    sil.outputConnectors[0].connect(trail)
    fade.outputConnectors[0].connect(trail)
    prev.par.top = trail
    for top in (prev, fade):
        top.par.format = 'rgba16float'
    return env, trail


def build_wall_source(base):
    """The wall: only the words (greeting + what the visitor says); all the rest is the flower
    and its particles. Showball on = the whole old emotion screen (line ball, silhouette, hands)."""
    parts = []
    for i, name in enumerate(('words',)):
        sel = place(base.create(selectTOP, 'wall_' + name), 400, 300 + 120 * i)
        sel.par.top = '/project1/emotion/' + name
        parts.append(sel)
    env, people = build_scene(base)
    wall_min = place(base.create(compositeTOP, 'wall_no_ball'), 600, 300)   # words + the emotion's scene
    wall_min.par.operand = 'add'
    wall_min.par.outputresolution = 'custom'
    wall_min.par.resolutionw, wall_min.par.resolutionh = W, H
    for top in (parts[0], env, people):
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
# Kantan's editor fills the Mac's own screen (the projector shows the points live while you drag)
edit_win = kantan.op('editWindow')
if edit_win is not None:
    edit_win.par.justifyoffsetto = 'specifydisplay'
    edit_win.par.display = next((m.index for m in monitors if m.isPrimary), 0)
    edit_win.par.size = 'fill'
# every new Kantan shape is filled with the flower picture by itself (checked once a second)
autofill = place(base.create(executeDAT, 'kantan_autofill'), 1000, -450)
autofill.text = '''def onFrameStart(frame):
    if frame % 60:
        return
    shapes = op('kantan/kantanMapper/project/allShapes')
    for item in (shapes.children if shapes else []):
        p = item.op('parameters')
        if p is not None and hasattr(p.par, 'Texture') and not p.par.Texture.eval():
            p.par.Texture = parent().op('flower_layer').path
            p.par.Showtexture = True
            p.par.Colorr = p.par.Colorg = p.par.Colorb = p.par.Colora = 1
    return
'''
autofill.par.framestart = True
flower_warped = place(base.create(selectTOP, 'flower_mapped'), 1200, -300)
flower_warped.par.top = kantan.op('out1')
screen_in = place(base.create(selectTOP, 'screen'), 800, 50)
screen_in.par.top = build_wall_source(base).path
wall_warped = warp('wall', screen_in, 1000, 50)

# --- Fill mode: particles leave the edge of the shape you drew in Kantan, out onto the wall -----
# The shape is only known on screen, so: Kantan's picture -> small mask -> its edge -> particles
# there, moving outwards (screen space, half size, smoothed up like the others).
EDGE_CODE = """
import math
import cv2
import numpy as np
W, H = %(w)d, %(h)d             # particle picture (full screen size: crisp dots)
ASPECT = %(aspect)r
MAX, RATE = %(max)d, %(rate)r
LIFE, SPEED, SWIRL, KICK = %(life)r, %(speed)r, %(swirl)r, %(kick)r
BURST = %(burst)d
# per emotion: (how many, how fast) - angry calms down, sad leaves room for the rain
FEEL = {'angry': (0.4, 0.5), 'sad': (0.5, 0.8), 'happy': (1.4, 1.5), 'bored': (0.16, 0.7)}
BODY_PUSH, BODY_SWIRL = 4.0, 2.5   # where the body moves: particles are pushed and swirled (happy / bored)
# bored: colourful particles, big and small; only a waving hand makes them flow
BALLS, MAX_BALLS = 0.2, 110        # this share of the particles are bigger ones (the rest are dots)
GRAVITY, BOUNCE = 0.10, 0.8        # the bigger ones sink slowly and bounce on the floor, the sides and the flower
HAND_REACH, HAND_GRAB = 0.7, 14.0  # a waving hand carries the particles around it along
ARM_SPEED = 0.7                    # an arm moving faster than this (picture heights / s) is a wave
TOP_SPEED = 2.2
GAIN = %(gain)r
PART_AWAY = 9.0                    # particles inside the silhouette are pushed out of it: it parts them
LIVELY = 0.9                       # happy / bored: extra wandering so the particles keep moving
rng = np.random.default_rng()
state = {'pos': np.zeros((0, 2)), 'vel': np.zeros((0, 2)), 'age': np.zeros(0), 'life': np.zeros(0),
         'hue': np.zeros(0), 'size': np.zeros(0), 't': None, 'carry': 0.0, 'was': ''}

def onSetupParameters(scriptOp):
    return

def onPulse(par):
    return

def body_flow(now):
    # a fast waving arm, seen in the outline (a waving hand is often too blurred for the hand tracker):
    # its speed in picture heights per second. Standing, swaying or the whole body walking = nothing
    code = op('/project1/emotion/silhouette_code')
    target = code.module.state.get('target') if code is not None else None
    if target is None:
        return None
    when = code.module.state['t']                      # when this mask came from the camera
    if state.get('flow_t') != when:
        cur = (np.clip(target, 0, 1) * 255).astype(np.uint8)
        cur = cv2.GaussianBlur(cur, (0, 0), 1.5)
        old, gap = state.get('flow_img'), when - state.get('flow_t', -9)
        if old is not None and old.shape == cur.shape and 0.02 < gap < 0.5:
            f = cv2.calcOpticalFlowFarneback(old, cur, None, 0.5, 2, 17, 2, 5, 1.1, 0)
            f = cv2.GaussianBlur(f, (0, 0), 3.0) / gap
            f[..., 0] *= 2 * ASPECT / cur.shape[1]
            f[..., 1] *= 2 / cur.shape[0]
            quick = np.hypot(f[..., 0], f[..., 1]) > ARM_SPEED
            if quick.sum() > 0.45 * max(1, (cur > 127).sum()):    # most of the body moves: walking, not waving
                quick[:] = False
            f[~quick] = 0
            state['flow'] = f
        state.update(flow_img=cur, flow_t=when)
    if now - state.get('flow_t', -9) > 0.35:
        return None
    return state.get('flow')

def play(pos, vel, size, mask, w, kick, now, dt):
    # bored: a waving hand takes the particles along; the bigger ones bounce. Changes pos and vel in place
    vel *= 1 - 0.5 * w * dt                                # it comes to rest again
    flow = body_flow(now)
    if flow is not None:
        fh, fw = flow.shape[:2]
        f = flow[np.clip(((pos[:, 1] + 1) / 2 * fh).astype(int), 0, fh - 1),
                 np.clip(((pos[:, 0] / ASPECT + 1) / 2 * fw).astype(int), 0, fw - 1)]
        near = np.clip(np.hypot(f[:, 0], f[:, 1]) / ARM_SPEED, 0, 1)
        vel += (f * 1.5 - vel) * (near * min(1.0, HAND_GRAB * w * dt))[:, None]
    h = op('/project1/emotion/hands_smooth')
    for i in range(min(2, int(round(h['n'].eval())))):
        hx, hy = (h['h%%dx' %% i].eval() * 2 - 1) * ASPECT, 1 - 2 * h['h%%dy' %% i].eval()
        hv = np.array([h['h%%dvx' %% i].eval() * 2 * ASPECT, -2 * h['h%%dvy' %% i].eval()])
        fast = min(1.0, max(0.0, float(np.hypot(*hv)) - 0.15) / 0.35)      # a hand held still does nothing
        rel = pos - (hx, hy)
        dist = np.hypot(rel[:, 0], rel[:, 1]) + 1e-3
        near = np.clip(1 - dist / HAND_REACH, 0, 1)
        vel += (hv * 1.8 - vel) * (near * fast * min(1.0, HAND_GRAB * w * dt))[:, None]
    ball = size > 0
    if ball.any():
        r = size / H * 2
        vel[ball, 1] -= GRAVITY * dt
        low = ball & (pos[:, 1] < r - 1)
        pos[low, 1] = (r - 1)[low]
        vel[low, 1] = np.abs(vel[low, 1]) * BOUNCE
        tired = low & (vel[:, 1] < 0.06)                  # nearly lying still: hop again, higher on the beat
        vel[tired, 1] = rng.uniform(0.12, 0.3, int(tired.sum())) * (1 + 0.6 * kick)
        high = ball & (pos[:, 1] > 1 - r)
        pos[high, 1] = (1 - r)[high]
        vel[high, 1] = -np.abs(vel[high, 1]) * BOUNCE
        side = ball & (np.abs(pos[:, 0]) > ASPECT - r)
        sign = np.sign(pos[side, 0])
        pos[side, 0] = sign * (ASPECT - r)[side]
        vel[side, 0] = -sign * np.abs(vel[side, 0]) * BOUNCE
        mh, mw = mask.shape                               # the flower: they bounce off its edge
        soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 4.0)
        gy, gx = np.gradient(soft)
        ix = np.clip(((pos[:, 0] / ASPECT + 1) * 0.5 * mw).astype(int), 0, mw - 1)
        iy = np.clip(((pos[:, 1] + 1) * 0.5 * mh).astype(int), 0, mh - 1)
        hit = ball & (mask[iy, ix] > 0.5)
        n = -np.stack([gx[iy, ix], gy[iy, ix]], 1)
        n /= np.hypot(n[:, 0], n[:, 1])[:, None] + 1e-6
        into = np.minimum(0, (vel * n).sum(1))
        vel[hit] += (n * (-(1 + BOUNCE) * into + 1.5 * dt)[:, None])[hit]
    speed = np.hypot(vel[:, 0], vel[:, 1])
    vel *= np.minimum(1, TOP_SPEED / (speed + 1e-6))[:, None]

def draw_balls(out_img, pos, age, life, size, rgb, gain):
    # the same plain glowing points as the dots, only bigger; they fade in and out like the dots
    # (gain: combine brightens the particle picture this much; undone here, or they turn white)
    glow = np.minimum(1, age / 0.3) * np.clip((life - age) / 1.5, 0, 1)
    x = ((pos[:, 0] / ASPECT + 1) * 0.5 * W - 0.5) * 16
    y = ((pos[:, 1] + 1) * 0.5 * H - 0.5) * 16
    for i in np.argsort(glow):                             # the brightest on top
        c = (rgb[i] * 0.6 + 0.4) * 255 / gain * glow[i]
        cv2.circle(out_img, (int(x[i]), int(y[i])), int(size[i] * 16), (int(c[0]), int(c[1]), int(c[2]), 255),
                   -1, cv2.LINE_AA, 4)

def body_points(d, now):
    # where the body moves (camera, from the silhouette) -> places in the picture, with strength
    bm = op('/project1/emotion/orb/body_motion')
    if bm is None or bm.numChans == 0:
        return []
    pts = []
    raw = []
    for k in range(bm.numChans // 3):
        sx = bm['b%%ds' %% k]
        if sx is None or sx.eval() <= 0:
            continue
        raw.append((bm['b%%dx' %% k].eval(), 1 - bm['b%%dy' %% k].eval(), sx.eval()))   # uv, y up
    wh = d['w_happy'].eval()             # (bored has its own: play)
    for u, v, st in raw:
        if wh > 0.01:
            pts.append(((u * 2 - 1) * ASPECT, v * 2 - 1, st * wh, 0.5))
    return pts

def person_push(pos, d, now):
    # the silhouette parts the particles: inside the body -> pushed out (down the mask's slope)
    code = op('/project1/emotion/silhouette_code')
    img = code.module.state.get('img') if code is not None else None
    if img is None:
        return None
    m = img[..., 0]
    key = id(img), float(m.sum())
    if state.get('soft_key') != key:                   # blur it wide (once per new mask): even in the
        soft = m.astype(np.float32)                    # middle of the body there is a way out
        for _ in range(3):
            for ax in (0, 1):
                c = np.cumsum(np.pad(soft, [(6, 6) if a == ax else (0, 0) for a in (0, 1)], mode='edge'), axis=ax)
                hi = np.take(c, range(12, c.shape[ax]), axis=ax)
                lo = np.take(c, range(0, c.shape[ax] - 12), axis=ax)
                soft = (hi - lo) / 12
        state['soft'], state['grad'], state['soft_key'] = soft, np.gradient(soft), key
    soft, (gy, gx) = state['soft'], state['grad']      # rows go up, like y
    mh, mw = m.shape
    acc = np.zeros_like(pos)
    w = min(1.0, d['w_happy'].eval())
    u = (pos[:, 0] / ASPECT + 1) / 2
    v = (pos[:, 1] + 1) / 2
    ix = np.clip((u * mw).astype(int), 0, mw - 1)
    iy = np.clip((v * mh).astype(int), 0, mh - 1)
    inside = np.maximum(m[iy, ix], soft[iy, ix])            # in the body, or right next to it
    dx, dy = -gx[iy, ix] * mw / ASPECT, -gy[iy, ix] * mh    # out of the body
    norm = np.hypot(dx, dy) + 1e-6
    acc[:, 0] += dx / norm * inside * PART_AWAY * w
    acc[:, 1] += dy / norm * inside * PART_AWAY * w
    return acc

def onCook(scriptOp):
    m = parent()
    d = op('drive')
    now = absTime.seconds
    dt = 0 if state['t'] is None else min(0.05, max(0.0, now - state['t']))
    state['t'] = now
    pos, vel, age, life, hue = state['pos'], state['vel'], state['age'], state['life'], state['hue']
    size = state['size']               # 0 = a dot, else a ball's radius in pixels
    on = m.par.Fill.eval() and not d['calibrate'].eval()
    kick = d['kick'].eval()
    mode = op('/project1/emotion/status')['state', 1].val
    got = op('shape_mask').numpyArray(delayed=True)            # last frame's: no waiting for the graphics card
    if got is not None:
        state['mask'] = got[:, :, 3].copy()
    if state.get('mask') is None:
        return
    mask = state['mask']                                       # rows go up, like y
    mh, mw = mask.shape
    ys_in, xs_in = np.nonzero(mask > 0.5)
    if len(xs_in):                     # the flower's centre and size (the ripples start there)
        state['cx'] = float(((xs_in.mean() + 0.5) / mw * 2 - 1) * ASPECT)
        state['cy'] = float((ys_in.mean() + 0.5) / mh * 2 - 1)
        state['rad'] = float(math.sqrt(len(xs_in) / (mw * mh) * 4 * ASPECT / math.pi))

    weights = {e: d['w_' + e].eval() for e in FEEL}
    many = 1 + sum(w * (FEEL[e][0] - 1) for e, w in weights.items())
    feeling = op('/project1/emotion/status')['emotion', 1].val
    showing = mode in ('bloom', 'farewell')
    if showing and feeling not in ('happy', 'angry', 'bored'):
        many = 0.0                     # sad: only the rain and the garden, no particles
        age = age + dt * 4             # (what is left fades quickly)
    quick = 1 + sum(w * (FEEL[e][1] - 1) for e, w in weights.items())
    colourful = showing and feeling == 'bored'

    state['carry'] += RATE * d['emit'].eval() * m.par.Particles.eval() * (1 + KICK * kick) * many * dt * on
    # the bloom starts: throw a burst out (once the emotion is known: it arrives just after the state)
    ready = mode == 'bloom' and feeling in FEEL
    burst = ready and state['was'] != 'bloom' and on and feeling != 'sad'
    state['was'] = 'bloom' if ready else ('' if mode != 'bloom' else state['was'])
    n = min(int(state['carry']) + ((BURST // 6 if colourful else BURST) if burst else 0), MAX - len(age))
    state['carry'] -= int(state['carry'])
    fast = 2.5 if burst else 1.0
    if n > 0:
        inside = mask > 0.5
        edge = inside & ~(np.roll(inside, 1, 0) & np.roll(inside, -1, 0) &
                          np.roll(inside, 1, 1) & np.roll(inside, -1, 1))
        ys, xs = np.nonzero(edge)
        if len(xs):
            pick = rng.integers(0, len(xs), n)
            gy, gx = np.gradient(mask)                         # points into the shape
            nx, ny = -gx[ys[pick], xs[pick]] / ASPECT, -gy[ys[pick], xs[pick]]
            norm = np.hypot(nx, ny) + 1e-6
            out = np.stack([nx / norm, ny / norm], 1)
            jitter = rng.random((n, 2)) - 0.5
            new_pos = np.stack([((xs[pick] + 0.5 + jitter[:, 0]) / mw * 2 - 1) * ASPECT,
                                (ys[pick] + 0.5 + jitter[:, 1]) / mh * 2 - 1], 1)
            speed = rng.uniform(*SPEED, n) * (1 + KICK * kick) * fast * quick * rng.uniform(0.6, 1.4, n)
            pos = np.concatenate([pos, new_pos])
            vel = np.concatenate([vel, out * speed[:, None]])
            age = np.concatenate([age, np.zeros(n)])
            life = np.concatenate([life, rng.uniform(*LIFE, n)])
            hue = np.concatenate([hue, rng.random(n) if colourful else -np.ones(n)])   # -1 = white
            balls = (rng.random(n) < BALLS) & colourful
            balls &= np.cumsum(balls) <= MAX_BALLS - int((size > 0).sum())
            size = np.concatenate([size, balls * (1.8 + 6.5 * rng.random(n) ** 2.5)])     # many small, a few big
            life[len(life) - n:][balls] *= 1.6

    if len(age):
        px, py = pos[:, 0] * 4.0 + now * 0.3, pos[:, 1] * 4.0 - now * 0.23
        flow = np.stack([np.sin(px) * np.cos(py), -np.cos(px) * np.sin(py)], 1)   # small eddies
        vel += flow * SWIRL * quick * dt
        vel *= 1 - 0.25 * dt
        dance = d['w_happy'].eval()                       # (bored: only the hands, see play)
        if dance > 0.01:                                  # keep moving: a slow wandering of their own
            ang = np.sin(pos[:, 0] * 2.3 + now * 0.9) * 3 + np.cos(pos[:, 1] * 1.9 - now * 0.7) * 3
            vel += np.stack([np.cos(ang), np.sin(ang)], 1) * LIVELY * min(1.0, dance) * dt
            push = person_push(pos, d, now)
            if push is not None:
                vel += push * dt
                vel *= 1 - 0.6 * min(1.0, dance) * dt        # a little extra calm so it parts, not explodes
        for bx, by, st, reach in body_points(d, now):      # dancing: pushed and swirled by the body
            rel = pos - (bx, by)
            dist = np.hypot(rel[:, 0], rel[:, 1]) + 1e-3
            near = np.clip(1 - dist / reach, 0, 1) ** 2
            rad = rel / dist[:, None]
            swirl = np.stack([-rad[:, 1], rad[:, 0]], 1)
            vel += (rad * BODY_PUSH + swirl * BODY_SWIRL) * (st * near)[:, None] * dt
        if weights['bored'] > 0.01:
            play(pos, vel, size, mask, min(1.0, weights['bored']), kick, now, dt)
        absorb = d['absorb'].eval()
        gone = np.zeros(len(age), bool)
        if absorb > 0.01 and len(xs_in):  # process: everything is drawn back into the flower
            to = np.array([state['cx'], state['cy']]) - pos
            vel += to * (2.5 * absorb * dt) - vel * (1.5 * absorb * dt)
            ix = np.clip(((pos[:, 0] / ASPECT + 1) * 0.5 * mw).astype(int), 0, mw - 1)
            iy = np.clip(((pos[:, 1] + 1) * 0.5 * mh).astype(int), 0, mh - 1)
            # reached the flower: taken in (only while really absorbing, and not the newly born:
            # the bloom's burst starts on the edge while the absorb is still fading out)
            gone = (mask[iy, ix] > 0.5) & (absorb > 0.5) & (age > 0.5)
        pos += vel * dt
        age += dt * np.where((size > 0) & (not colourful), 4.0, 1.0)      # (bored is over: the balls go)
        keep = (age < life) & ~gone & (np.abs(pos[:, 0]) < ASPECT + 0.1) & (np.abs(pos[:, 1]) < 1.1)
        pos, vel, age, life, hue, size = pos[keep], vel[keep], age[keep], life[keep], hue[keep], size[keep]
    state.update(pos=pos, vel=vel, age=age, life=life, hue=hue, size=size)

    img = np.zeros((H, W, 3), np.float32)
    if len(age):
        x = (pos[:, 0] / ASPECT + 1) * 0.5 * W - 0.5
        y = (pos[:, 1] + 1) * 0.5 * H - 0.5
        bright = np.minimum(1, age / 0.3) * (1 - age / life) ** 1.5 * (size == 0)      # (balls: drawn below)
        # colour: white, or (bored) a soft pastel each
        hh = np.where(hue < 0, 0, hue)[:, None] + np.array([0, 2 / 3, 1 / 3])
        rgb = 0.45 + 0.55 * np.clip(np.abs((hh %% 1) * 6 - 3) - 1, 0, 1)
        rgb[hue < 0] = 1.0
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = x - x0, y - y0
        for dx, dy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                            (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            xi, yi = x0 + dx, y0 + dy
            ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            for ch in range(3):
                np.add.at(img[..., ch], (yi[ok], xi[ok]), (bright * wgt * rgb[:, ch])[ok])
    # 8-bit RGBA: a quarter of the bytes of float to copy every frame (one channel isn't accepted)
    out_img = cv2.cvtColor(cv2.convertScaleAbs(img, alpha=255), cv2.COLOR_RGB2RGBA)
    b = size > 0
    if b.any():
        draw_balls(out_img, pos[b], age[b], life[b], size[b], rgb[b],
                   max(1.0, GAIN * (0.6 + d['light'].eval()) * m.par.Brightness.eval()))
    scriptOp.copyNumpyArray(out_img)
    return
""" % dict(w=W, h=H, aspect=W / H, max=EDGE_MAX, rate=EDGE_RATE, life=PART_LIFE, burst=BURST,
           speed=PART_SPEED, swirl=PART_SWIRL, kick=PART_KICK, gain=EDGE_GAIN)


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
uniform vec4 uMode;     // calibrate, -, bored weight
uniform vec4 uParts;    // r g b (emotion colour), particle brightness
out vec4 fragColor;
void main() {
    vec4 wall = texture(sTD2DInputs[0], vUV.st);
    vec4 flower = texture(sTD2DInputs[1], vUV.st);
    vec3 parts = texture(sTD2DInputs[2], vUV.st).rgb;
    vec3 col = flower.rgb;
    if (uMode.x < 0.5) {                       // (calibrate: the outline only)
        col += wall.rgb * (1.0 - flower.a);    // no lines / words on the petals
        // white particles take the flower's colour; colourful ones (bored) keep their own
        vec3 tint = mix(mix(uParts.rgb, vec3(1.0), 0.45), vec3(1.0), uMode.z);
        col += tint * parts * uParts.w * (1.0 - flower.a);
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
combine.par.vec0valuez.expr = "%s['w_bored']" % D
combine.par.vec1name = 'uParts'
TINT_OF = ("(%s.par.Tint%%s + (%s['%%s'] - %s.par.Tint%%s) * %s.par.Emotionmix * %s['bloomness'])"
           % (P, D, P, P, D))
for axis, e in zip('xyzw', tuple(TINT_OF % (c, c, c) for c in 'rgb') +
                   ("%r * (0.6 + %s['light']) * %s.par.Brightness" % (EDGE_GAIN, D, P),)):
    getattr(combine.par, 'vec1value%s' % axis).expr = e
out = place(base.create(nullTOP, 'out'), 1600, -150)
out.inputConnectors[0].connect(combine)

# speed: no little pictures in the nodes (22 -> 31 fps), no line ball unless it is shown
for o in base.findChildren(depth=1):
    o.viewer = False
for name in ('lines_render', 'dust_render'):
    if emotion.op('orb/' + name) is not None:
        emotion.op('orb/' + name).par.render.expr = "op('%s').par.Showball" % base.path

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
