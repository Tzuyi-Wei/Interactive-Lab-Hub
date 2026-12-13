# The screen + music side of the emotion flow (flower_brain.py on the Mac is the brain).
# Run td_setup_music.py first, then inside TouchDesigner (Textport) paste:
#   exec(open('/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/td_setup_emotion.py').read())
# Running it again rebuilds /project1/emotion from scratch.
#
# flower_brain.py -> TouchDesigner, port 7001:
#   /state s          idle greet listen process bloom farewell cooldown
#   /prompt s         the sentence the flower says (shown in the middle of the screen)
#   /transcript s     what the visitor said so far (shown at the bottom)
#   /emotion s f      happy / sad / angry / bored (or none) + intensity 0-1
#   /voice f          how loud the visitor speaks right now (during listen)
#   /level f          flower light level
#   /petals f         where the petals are going, 0 closed - 1 open (the projection mapping follows it)
# Inside /project1/emotion:
#   from_brain     OSC In DAT (port 7001) -> osc_callbacks -> status table + the settings below
#   mix            volume / ball size / pulse / wobble / text fades per state, smoothed by mix_smooth
#   orb            the friend's lines + particles, moved by the song's kick (audioAnalysis)
#   prompt_text, transcript_text   the words on screen
#   display        ball + words: open its viewer, or press Open on 'window' for a full window
# Music: /project1/music/song switches to music/<emotion>.wav (or .mp3) if you put one there,
# otherwise music/placeholder_<emotion>.wav. It is silent except during bloom / farewell.
# The music levels now go to flower_brain.py (127.0.0.1:7100) instead of the Pi:
# the brain decides what the flower does.

import os

CODE_DIR = '/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code'
MUSIC_DIR = os.path.join(os.path.dirname(CODE_DIR), 'music')
PORT_IN = 7001
BRAIN = ('127.0.0.1', 7100)
W, H = 1280, 720      # TouchDesigner Non-Commercial caps images at 1280x1280
# the look is a friend's audio-reactive piece with his settings (see 'the friend's piece' below)
# refined: same structure, finer sizes; KICK below is the song's kick, 0 (quiet) - 1 (hit)
BALL_SIZE = 0.8      # ball size compared with his
WIRE_WIDTH = 1.0     # line width (pixels)
WIRE_ALPHA = 0.55    # line strength
WIRE_NOISE = 0.35    # how bent the wire ball is when quiet (his: 0.7)
WIRE_KICK = 0.35     # extra bend on a kick (his: up to 4.3 more)
DUST_SIZE = 4.0      # sprite size in pixels when quiet (the round dot inside is ~60%; his: 8.6 px squares)
DUST_KICK = 4.0      # extra pixels on a kick (his: up to 34)
FLOW_NOISE = 0.15    # how much the particles swirl when quiet (his: 1.15)
FLOW_KICK = 0.3      # extra swirl on a kick (his: up to 6.5 more)
DUST_DROP = 0.6      # move the particle cloud down so the ball is in the middle
KICK_SMOOTH = 0.3    # seconds of smoothing on the kick (his: 0.2; higher = calmer)
# hands in bloom: each hand is a force in the particle system
HAND_REACH = 0.9     # how far from a hand the particles feel it (ball radius = 1)
HAND_PUSH = 6.0      # push away from the hand (more when the hand moves fast)
HAND_SWIRL = 4.0     # and swirl around it, so they flow instead of just scattering
# the whole body in bloom (Pi camera silhouette): where it moves, the particles are pushed and swirled
BODY_FORCES = 6      # how many places of movement act on the particles at once
BODY_REACH = 0.8     # how far each one reaches (ball radius = 1)
BODY_PUSH = 5.0
BODY_SWIRL = 3.0
# the wire ball in bloom: two hands = zoom it, a pinch (thumb to index finger) = hook a line and pull
ZOOM_MIN, ZOOM_MAX = 0.6, 1.8
HOOK_GRAB = 0.5      # how close (screen units, screen ~8.2 wide) a pinch must be to a corner to hook it
HOOK_REACH = 0.45    # how much of the ball around the hooked corner comes along (ball radius = 1)
HOOK_SPRING = 40.0   # when let go: how fast the line snaps back
HOOK_DAMP = 3.0      # low = it twangs a few times like a string
BLOOM = dict(pregamma=2.35, prebrightness=1.46, bloomintensity=0.45)   # the friend's bloom settings
SHADOW_SIZE = 60     # dark cloud behind the words
SHADOW_STRENGTH = 3.0
ORB_FREQ = 16        # how many lights on the ball (sphere subdivision, ~2600 points)
DOT_SIZE = 0.06      # size of one light (the ball is big now, so the lights are finer)
ORB_Y = 0.0          # ball in the middle of the screen
FONT = 'Baskerville' # elegant serif for every line on screen
# the physical flower stands in front of the bottom of the screen: keep every line in the upper part
PROMPT_Y = 290       # the flower's greeting, pixels above the middle: near the top, above the projected flower
TRANSCRIPT_Y = 290   # what the visitor says: in the same place (it replaces the greeting)
TEXT_SHOW = 4.0      # seconds a line stays before it fades (fade in 0.8 s, fade out 1.2 s)
TEXT_FADE_IN, TEXT_FADE_OUT = 0.8, 1.2
DANCE_RADIUS = 1.4   # how far from a hand the lights react (screen is ~14.7 units wide)
DANCE_PUSH = 12.0    # how hard a hand pushes the lights away
DANCE_DRAG = 2.0     # how much the lights follow the hand's movement
DANCE_SPRING = 3.0   # how fast they flow back onto the ball
DANCE_DAMP = 3.6     # ~2*sqrt(SPRING): they glide back without bouncing
HAND_DOT = 0.025     # size of the light that shows where a hand is (fraction of the screen)
TRAIL_KEEP = 0.955   # per frame (60 fps): the afterimage fades in about half a second
# the visitor's silhouette from the Pi camera (pi_camera.py), shown in bloom as a glowing outline
SIL_PORT = 7003      # UDP: the person mask from the Pi
SIL_OUTLINE = 0.6    # outline brightness
SIL_FILL = 0.10      # faint glow inside the body
SIL_SOFT = 24        # blur before the outline (smooths the small mask's steps; also = line softness)
SIL_KEEP = 0.94      # afterimage per frame (higher = longer trail, ~0.94 fades in ~1 s)

# per emotion: ball colour, how the ball dances, what the flower says in bloom
#   size    ball size (1 = normal)
#   pulse   how much the music slowly swells the ripples (never on the beat: it flows, no jumping)
#   wobble  how much the surface ripples (low = calm round ball, high = spiky)
EMOTIONS = {
    'happy': dict(color=(1.0, 0.7, 0.35), size=1.75, pulse=0.35, wobble=0.35,
                  words="Your joy is blooming."),
    'sad': dict(color=(0.35, 0.55, 1.0), size=1.55, pulse=0.1, wobble=0.12,
                words="It's okay to feel sad.\nI'm here with you."),
    'angry': dict(color=(1.0, 0.25, 0.1), size=1.75, pulse=0.45, wobble=0.5,
                  words="Let it out.\nI'll hold it for you."),
    'bored': dict(color=(0.7, 0.72, 0.78), size=1.6, pulse=0.04, wobble=0.04,
                  words="Some days are quiet.\nThat's okay too."),
    'none': dict(color=(1.0, 0.65, 0.85), size=1.6, pulse=0.0, wobble=0.15, words=''),
}
# per state: music volume, ball size, pulse, wobble, prompt opacity, transcript opacity,
#            dance (how much the lights flow around the visitor's hands)
# (bloom takes size / pulse / wobble from the emotion)
STATES = {
    'idle':     (0.0, 1.2, 0.0, 0.12, 0.0, 0.0, 0.0),
    'greet':    (0.0, 1.6, 0.0, 0.2, 1.0, 0.0, 0.0),
    'listen':   (0.0, 1.6, 0.0, 0.15, 1.0, 1.0, 0.0),
    # from process on there are no words: only the flower, particles, light and music speak
    'process':  (0.0, 0.9, 0.0, 0.05, 0.0, 0.0, 0.0),   # the ball curls up while it "feels the words"
    'bloom':    (1.0, None, None, None, 0.0, 0.0, 1.0),   # dance with the visitor
    'farewell': (0.25, 0.6, 0.1, 0.05, 0.0, 0.0, 0.0),  # folds today's feelings away
    'cooldown': (0.0, 0.5, 0.0, 0.05, 0.0, 0.0, 0.0),
}

music = op('/project1/music')
if music is None:
    raise RuntimeError('run td_setup_music.py first, it makes /project1/music')

root = op('/project1')
old = root.op('emotion')
if old:
    old.destroy()
base = root.create(baseCOMP, 'emotion')


def place(node, x, y):
    node.nodeX, node.nodeY = x, y
    node.viewer = True
    return node


FLORI_MUSIC = os.path.join(os.path.dirname(CODE_DIR), 'Flori_Music')   # Kevin MacLeod, CC BY 4.0


def song_list(emotion):
    """Every track for this emotion (Flori_Music/0x_<emotion>_.../*.mp3); one is picked at random each bloom."""
    import glob
    found = sorted(glob.glob(os.path.join(FLORI_MUSIC, '*_%s_*' % emotion, '*.mp3')))
    return found or ([song_file(emotion)] if song_file(emotion) else [])


def song_file(emotion):
    for name in (emotion + '.wav', emotion + '.mp3', emotion + '.aiff', 'placeholder_' + emotion + '.wav'):
        path = os.path.join(MUSIC_DIR, name)
        if os.path.exists(path):
            return path
    return ''


missing = [e for e in EMOTIONS if e != 'none' and not song_list(e)]
if missing:
    print('no music for', missing, '- run make_placeholder_music.py on the Mac')

# --- what the brain told us ---------------------------------------------------
status = place(base.create(tableDAT, 'status'), 0, 0)
status.clear()
for k, v in (('state', 'idle'), ('prompt', ''), ('transcript', ''), ('emotion', 'none'),
             ('intensity', '0'), ('voice', '0'), ('level', '0'), ('petals', '0')):
    status.appendRow([k, v])

# --- values that fade between states -----------------------------------------
MIX = ('volume', 'size', 'pulse', 'wobble', 'prompt_a', 'transcript_a', 'dance')
mix = place(base.create(constantCHOP, 'mix'), 0, -200)
mix.seq.const.numBlocks = len(MIX)
for i, name in enumerate(MIX):
    setattr(mix.par, 'const%dname' % i, name)
    setattr(mix.par, 'const%dvalue' % i, STATES['idle'][i])
mix_smooth = place(base.create(lagCHOP, 'mix_smooth'), 200, -200)
mix_smooth.par.lag1, mix_smooth.par.lag2 = 1.2, 2.0      # fade in 1.2 s, out 2 s
mix_smooth.inputConnectors[0].connect(mix)

# hands from hand_tracker.py: n, then x y vx vy for two hands (0-1 screen units, y down)
HAND_CHANS = ('n', 'h0x', 'h0y', 'h0vx', 'h0vy', 'h1x', 'h1y', 'h1vx', 'h1vy', 'h0p', 'h1p')   # p = pinch
hands = place(base.create(constantCHOP, 'hands'), 0, -650)
hands.seq.const.numBlocks = len(HAND_CHANS)
for i, name in enumerate(HAND_CHANS):
    setattr(hands.par, 'const%dname' % i, name)
    setattr(hands.par, 'const%dvalue' % i, 0)

voice = place(base.create(constantCHOP, 'voice'), 0, -350)
voice.par.const0name, voice.par.const0value = 'voice', 0
voice_smooth = place(base.create(lagCHOP, 'voice_smooth'), 200, -350)
voice_smooth.par.lag1, voice_smooth.par.lag2 = 0.05, 0.4
voice_smooth.inputConnectors[0].connect(voice)

# --- the words on screen ------------------------------------------------------
# Words only at the start: the greeting fades in and STAYS until the visitor starts talking, then
# fades out while their own words appear (live). After listening there are no words at all.
text_times = place(base.create(constantCHOP, 'text_times'), 0, -800)   # when each line appeared
text_times.seq.const.numBlocks = 2
text_times.par.const0name, text_times.par.const0value = 'prompt_t', -1000
text_times.par.const1name, text_times.par.const1value = 'transcript_t', -1000


TT = "op('%s')" % text_times.path
FADE_IN = "min(1, max(0, (absTime.seconds - %s['%%s']) / %r))" % (TT, TEXT_FADE_IN)
# the greeting: in, then out once the visitor's words have started (after it appeared)
PROMPT_ENV = ("%s * (1 if %s['transcript_t'] < %s['prompt_t'] else "
              "max(0, 1 - (absTime.seconds - %s['transcript_t']) / %r))"
              % (FADE_IN % 'prompt_t', TT, TT, TT, TEXT_FADE_OUT))
TRANSCRIPT_ENV = FADE_IN % 'transcript_t'      # stays while they talk (the state fades it after)


def text_top(name, y, size, align_y, alpha_chan, env):
    t = place(base.create(textTOP, name), 400, y)
    t.par.outputresolution = 'custom'
    t.par.resolutionw, t.par.resolutionh = W, H
    t.par.font = FONT
    t.par.fontsizex = size
    t.par.wordwrap = True
    t.par.alignx = 'center'
    t.par.aligny = align_y
    t.par.bgalpha = 0
    t.par.fontcolorr, t.par.fontcolorg, t.par.fontcolorb = 0.96, 0.94, 0.9   # warm white
    t.par.fontalpha.expr = "op('%s')['%s'] * %s" % (mix_smooth.path, alpha_chan, env)
    t.par.text = ''
    return t


prompt_text = text_top('prompt_text', 0, 38, 'center', 'prompt_a', PROMPT_ENV)
prompt_text.par.positiony = PROMPT_Y
transcript_text = text_top('transcript_text', -200, 26, 'center', 'transcript_a', TRANSCRIPT_ENV)
transcript_text.par.positiony = TRANSCRIPT_Y
transcript_text.par.fontcolorr, transcript_text.par.fontcolorg, transcript_text.par.fontcolorb = 0.8, 0.8, 0.84
# the picture (ball, music) shows once the flower's line has faded away
SHOW_PICTURE = "1"   # (the picture no longer waits for the words: they are only at the start)

def composite(name, x, y, operand, inputs):
    c = place(base.create(compositeTOP, name), x, y)
    c.par.operand = operand
    c.par.outputresolution = 'custom'
    c.par.resolutionw, c.par.resolutionh = W, H
    for top in inputs:
        top.outputConnectors[0].connect(c)
    return c


# --- the ball of lights --------------------------------------------------------
# ~3000 points on a sphere, a noise ripple on top, each point drawn as a soft round light
# (additive, so overlapping lights get brighter). The ball breathes, swells with the bass,
# jumps on the kick and turns slowly; its colour follows the emotion.
M, V = "op('%s')" % mix_smooth.path, "op('%s')['voice']" % voice_smooth.path
# the music's slow loudness (2-3 s smoothing in td_setup_music.py): moves the ripples, never on the beat
MUSIC_SLOW = "op('/project1/music/levels')['open']"
orb = place(base.create(baseCOMP, 'orb'), 400, 200)

orb_color = place(base.create(constantCHOP, 'orb_color'), 0, -500)
orb_color.seq.const.numBlocks = 3
for i, (name, v) in enumerate(zip('rgb', EMOTIONS['none']['color'])):
    setattr(orb_color.par, 'const%dname' % i, name)
    setattr(orb_color.par, 'const%dvalue' % i, v)
orb_color_smooth = place(base.create(lagCHOP, 'orb_color_smooth'), 200, -500)
orb_color_smooth.par.lag1 = orb_color_smooth.par.lag2 = 1.5
orb_color_smooth.inputConnectors[0].connect(orb_color)
C = "op('%s')" % orb_color_smooth.path

sphere = orb.create(sphereSOP, 'sphere')
sphere.par.type = 'poly'
sphere.par.freq = ORB_FREQ
scatter = orb.create(noiseSOP, 'scatter')   # fixed random jitter: lights off the regular grid
scatter.par.period = 0.03
scatter.par.amp = 0.18
scatter.inputConnectors[0].connect(sphere)
spin = orb.create(transformSOP, 'spin')    # turn the points, not the dots: every light keeps facing us
spin.par.ry.expr = 'absTime.seconds * 10'
spin.inputConnectors[0].connect(scatter)
ripple = orb.create(noiseSOP, 'ripple')
ripple.inputConnectors[0].connect(spin)
ripple.par.period = 1.2
ripple.par.amp.expr = "%s['wobble'] * 0.6 + %s['pulse'] * %s + 0.3 * %s" % (M, M, MUSIC_SLOW, V)
ripple.par.tx.expr = 'absTime.seconds * 0.35'   # the ripple flows over the surface
ripple.par.ty.expr = 'absTime.seconds * 0.2'
points = orb.create(soptoCHOP, 'points')   # one sample per light: tx ty tz
points.par.sop = ripple

# the dance: every light is a little spring. Hands near it push it away and drag it
# along the way they move; when the hands leave, the lights flow back onto the ball.
# Strength follows mix 'dance' (1 only in bloom), so the rest of the flow stays calm.
DANCE_CODE = """
import math
import numpy as np

RADIUS = %(radius)r    # how far from a hand the lights feel it (world units, screen is ~14.7 wide)
PUSH = %(push)r       # push away from the hand
DRAG = %(drag)r       # follow the hand's movement
SPRING = %(spring)r   # pull back to the ball
DAMP = %(damp)r       # calm down (higher = less bouncy)
HALF_H = 10 * math.tan(math.radians(22.5))   # camera at z=10, fov 45: half the screen height
ASPECT = %(aspect)r
state = {}

def onCook(scriptOp):
    src = scriptOp.inputs[0]
    base = np.stack([src['tx'].numpyArray(), src['ty'].numpyArray(), src['tz'].numpyArray()], 1)
    n = len(base)
    now = absTime.seconds
    if state.get('n') != n:
        state.update(n=n, off=np.zeros((n, 3)), vel=np.zeros((n, 3)), t=now)
    dt = min(0.05, max(1e-3, now - state['t']))
    state['t'] = now
    off, vel = state['off'], state['vel']

    geo = op('geo')
    scale = max(0.05, geo.par.scale.eval())
    centre_y = geo.par.ty.eval()
    dance = op('/project1/emotion/mix_smooth')['dance'].eval()
    h = op('/project1/emotion/hands')
    acc = -SPRING * off - DAMP * vel
    if dance > 0.01:
        world = (base + off) * scale
        world[:, 1] += centre_y
        for i in range(int(h['n'].eval())):
            hx = (h['h%%dx' %% i].eval() - 0.5) * 2 * HALF_H * ASPECT
            hy = (0.5 - h['h%%dy' %% i].eval()) * 2 * HALF_H
            hvx = h['h%%dvx' %% i].eval() * 2 * HALF_H * ASPECT
            hvy = -h['h%%dvy' %% i].eval() * 2 * HALF_H
            d = world[:, :2] - (hx, hy)
            dist = np.sqrt((d * d).sum(1)) + 1e-3
            near = np.clip(1 - dist / RADIUS, 0, 1) ** 2
            speed = min(math.hypot(hvx, hvy), 15.0)
            push = dance * PUSH * (0.3 + speed / 15.0) * near / dist
            acc[:, :2] += d * push[:, None] / scale
            acc[:, :2] += dance * DRAG * near[:, None] * np.array([hvx, hvy]) / scale
            acc[:, 2] += dance * PUSH * 0.3 * near / scale    # lift towards the viewer a little
    vel += acc * dt
    off += vel * dt
    out = np.ascontiguousarray((base + off).T, dtype=np.float32)   # TD needs each channel packed
    scriptOp.clear()
    scriptOp.copyNumpyArray(out, baseName='t')   # channels t1 t2 t3 = x y z
    return
""" % dict(radius=DANCE_RADIUS, push=DANCE_PUSH, drag=DANCE_DRAG, spring=DANCE_SPRING,
           damp=DANCE_DAMP, aspect=W / H)
dance_code = orb.create(textDAT, 'dance_code')
dance_code.text = DANCE_CODE
dance = orb.create(scriptCHOP, 'dance')
dance.par.callbacks = dance_code
dance.inputConnectors[0].connect(points)

texture = orb.create(circleTOP, 'dot_texture')   # white centre, soft edge, transparent around
texture.par.outputresolution = 'custom'
texture.par.resolutionw = texture.par.resolutionh = 128
texture.par.radiusx = texture.par.radiusy = 0.3       # fraction of the image
texture.par.softness = 0.12    # bright crisp core, only a thin soft rim = in focus
texture.par.fillcolorr = texture.par.fillcolorg = texture.par.fillcolorb = 1
texture.par.fillalpha = 1
texture.par.bgalpha = 0
texture.par.borderwidth = 0

mat = orb.create(constantMAT, 'dot_mat')
mat.par.colormap = texture
mat.par.blending = True
mat.par.srcblend, mat.par.destblend = 'sa', 'one'   # additive: lights add up
mat.par.depthwriting = False
mat.par.colorr.expr, mat.par.colorg.expr, mat.par.colorb.expr = ("%s['%s']" % (C, c) for c in 'rgb')

geo = orb.create(geometryCOMP, 'geo')
for child in list(geo.children):
    child.destroy()
dot = geo.create(rectangleSOP, 'dot')
# lights grow only a little when the ball grows (otherwise a big ball has coarse dots)
dot.par.sizex.expr = dot.par.sizey.expr = "%r * (1.2 / max(0.3, op('%s').par.scale)) ** 0.6" % (DOT_SIZE, geo.path)
dot.render = dot.display = True
geo.par.instancing = True
geo.par.instanceop = dance
geo.par.instancetx, geo.par.instancety, geo.par.instancetz = 't1', 't2', 't3'
geo.par.material = mat
geo.par.ty = ORB_Y
geo.par.scale.expr = "%s['size'] * (1 + 0.03 * math.sin(absTime.seconds * 0.8))" % M   # slow breathing only


# --- the friend's piece, with his exact settings (exampleaudioreactive.3.toe) -----------
# His kick: TouchDesigner's audioAnalysis palette on the song -> 'kick' -> 0.7..5 -> filter 0.2 s.
# The song's volume is 0 outside bloom / farewell, so the kick rests at 0.7 there.
song_in = orb.create(selectCHOP, 'song_in')
song_in.par.chop = '/project1/music/song'
analysis_box = orb.loadTox(app.samplesFolder + '/Palette/Tools/audioAnalysis.tox')
analysis_box.name = 'audio_analysis'
analysis = analysis_box.op('audioAnalysis')   # the palette file is a wrapper: the real one is inside
analysis.inputConnectors[0].connect(song_in)
# his analysis settings (the palette starts with only 'low' switched on)
for name, value in dict(Lowactive=True, Midactive=True, Highactive=True, Kickactive=True,
                        Snareactive=True, Rythmactive=True, Lowthresh=0.5, Lowgain=1.2,
                        Lowsmooth=0, Lowadd=0.079, Highgain=3.5, Kickthresh=0.209028,
                        Snarethresh=0.311515, Rythmthresh=49.4591).items():
    if hasattr(analysis.par, name):
        setattr(analysis.par, name, value)
kick_pick = orb.create(selectCHOP, 'kick_pick')
kick_pick.par.chop = analysis.op('out1')
kick_pick.par.channames = 'kick'
kick_range = orb.create(mathCHOP, 'kick_range')
kick_range.par.torange1, kick_range.par.torange2 = 0, 1   # refined: 0-1, the sizes below set how much
kick_range.inputConnectors[0].connect(kick_pick)
kick_filter = orb.create(filterCHOP, 'kick_filter')
kick_filter.par.width = KICK_SMOOTH
kick_filter.inputConnectors[0].connect(kick_range)
kick = orb.create(nullCHOP, 'kick')
kick.inputConnectors[0].connect(kick_filter)
KICK = "op('%s')['kick']" % kick.path
# both pieces keep his size in bloom and still grow / curl up with the flow (size 1.6 = his size)
SCALE = "%s['size'] / 1.6 * %r" % (M, BALL_SIZE)

# lines: a polygon sphere pushed around by noise whose amount is the kick, white Line MAT
wire_sphere = orb.create(sphereSOP, 'wire_sphere')
wire_sphere.par.type = 'poly'
wire_ripple = orb.create(noiseSOP, 'wire_ripple')
wire_ripple.inputConnectors[0].connect(wire_sphere)
wire_ripple.par.seed, wire_ripple.par.period, wire_ripple.par.harmon = 0.89, 1.41, 3
wire_ripple.par.amp.expr = "%r + %r * %s" % (WIRE_NOISE, WIRE_KICK, KICK)
wire_mat = orb.create(lineMAT, 'wire_mat')
wire_mat.par.linenearcolorr = wire_mat.par.linenearcolorg = wire_mat.par.linenearcolorb = 1
wire_mat.par.widthnear = wire_mat.par.widthfar = WIRE_WIDTH
wire_mat.par.linenearalpha = WIRE_ALPHA
wire_mat.par.blending = True
wire_mat.par.srcblend, wire_mat.par.destblend = 'sa', 'one'
wire_mat.par.depthwriting = False
lines = orb.create(geometryCOMP, 'lines')
for child in list(lines.children):
    child.destroy()
shape = lines.create(selectSOP, 'shape')
WIRE_TOUCH_CODE = """
import math
import numpy as np
ASPECT = %(aspect)r
HALF_H = 5 * math.tan(math.radians(22.5)) / ASPECT   # lines camera at z=5, horizontal fov 45
ZOOM_MIN, ZOOM_MAX = %(zmin)r, %(zmax)r
GRAB, REACH, SPRING, DAMP = %(grab)r, %(reach)r, %(spring)r, %(damp)r
state = {'n': -1, 'zoom': 1.0, 'ref': None, 'grab': [None, None], 't': 0.0}

def onSetupParameters(scriptOp):
    return

def onCook(scriptOp):
    scriptOp.copy(scriptOp.inputs[0])
    pts = scriptOp.points
    base = np.array([[p.x, p.y, p.z] for p in pts], np.float64)
    n = len(base)
    now = absTime.seconds
    if state['n'] != n:
        state.update(n=n, off=np.zeros((n, 3)), vel=np.zeros((n, 3)), grab=[None, None])
    dt = min(0.05, max(1e-3, now - state['t']))
    state['t'] = now
    off, vel = state['off'], state['vel']
    dance = op('/project1/emotion/mix_smooth')['dance'].eval()
    h = op('/project1/emotion/hands_smooth')
    hands = int(round(h['n'].eval())) if dance > 0.3 else 0
    scale = max(0.05, op('lines').par.scale.eval()) * state['zoom']

    def hand_xy(i):   # the hand on the z=0 plane in front of the camera
        return np.array([(h['h%%dx' %% i].eval() - 0.5) * 2 * HALF_H * ASPECT,
                         (0.5 - h['h%%dy' %% i].eval()) * 2 * HALF_H])

    # zoom: two hands, the ball follows how far apart they are (from when both came in)
    if hands >= 2:
        d = np.linalg.norm(hand_xy(0) - hand_xy(1))
        if state['ref'] is None:
            state['ref'] = (max(0.3, d), state['zoom'])
        target = min(ZOOM_MAX, max(ZOOM_MIN, state['ref'][1] * d / state['ref'][0]))
        rate = 6.0
    else:
        state['ref'] = None
        target, rate = 1.0, 0.8          # slowly back to normal
    state['zoom'] += (target - state['zoom']) * min(1.0, dt * rate)

    # hook: a pinching hand takes the nearest corner (as seen on screen) and pulls it along
    acc = -SPRING * off - DAMP * vel
    world = (base + off) * scale
    seen = world[:, :2] * (5.0 / np.maximum(0.5, 5.0 - world[:, 2:3]))
    held = np.zeros(n)
    pulls = np.zeros((n, 2))
    for i in range(2):
        if i >= hands or h['h%%dp' %% i].eval() < 0.5:
            state['grab'][i] = None
            continue
        hand = hand_xy(i)
        if state['grab'][i] is None:
            dist = np.linalg.norm(seen - hand, axis=1)
            k = int(np.argmin(dist))
            if dist[k] > GRAB:
                continue
            state['grab'][i] = k
        k = state['grab'][i]
        goal = hand * (5.0 - world[k, 2]) / 5.0 / scale       # where corner k must be to sit under the hand
        delta = goal - (base[k, :2] + off[k, :2])
        w = np.exp(-(np.linalg.norm(base - base[k], axis=1) / REACH) ** 2)
        pulls += w[:, None] * delta
        held = np.maximum(held, w)
    vel += acc * dt
    vel *= (1 - held)[:, None]
    off += vel * dt
    off[:, :2] += pulls * min(1.0, dt * 15)
    out = (base + off) * state['zoom']
    for p, (x, y, z) in zip(pts, out):
        p.x, p.y, p.z = float(x), float(y), float(z)
    return
""" % dict(aspect=W / H, zmin=ZOOM_MIN, zmax=ZOOM_MAX, grab=HOOK_GRAB, reach=HOOK_REACH,
           spring=HOOK_SPRING, damp=HOOK_DAMP)
wire_touch_code = orb.create(textDAT, 'wire_touch_code')
wire_touch_code.text = WIRE_TOUCH_CODE
wire_touch = orb.create(scriptSOP, 'wire_touch')
wire_touch.par.callbacks = wire_touch_code
wire_touch.inputConnectors[0].connect(wire_ripple)
shape.par.sop = wire_touch.path
shape.render = shape.display = True
lines.par.material = wire_mat
lines.par.scale.expr = SCALE
lines_cam = orb.create(cameraCOMP, 'lines_cam')
lines_cam.par.tz = 5
lines_light = orb.create(lightCOMP, 'lines_light')
lines_light.par.tz = 10
lines_render = orb.create(renderTOP, 'lines_render')
lines_render.par.camera = lines_cam
lines_render.par.geometry = lines.name
lines_render.par.lights = lines_light.name

# particles: 2000 points -> particles (2000/s, 4 s, up 0.3, damping 0.02) -> noise flow (kick)
dust_mat = orb.create(pointspriteMAT, 'dust_mat')
dust_mat.par.pointsize.expr = "%r + %r * %s" % (DUST_SIZE, DUST_KICK, KICK)
dust_mat.par.colormap = texture    # round soft-edged dots instead of squares
dust_mat.par.blending = True
dust_mat.par.srcblend, dust_mat.par.destblend = 'sa', 'one'   # additive: dots add up into light
dust_mat.par.depthwriting = False
# his sprites are white; ours take the emotion colour (half white, so it stays as light as his)
for c in 'rgb':
    getattr(dust_mat.par, 'color' + c).expr = "0.5 + 0.5 * %s['%s']" % (C, c)
dust = orb.create(geometryCOMP, 'dust')
for child in list(dust.children):
    child.destroy()
dust_src = dust.create(pointgeneratorPOP, 'point_gen')
dust_src.par.numpoints = 2000
dust_emit = dust.create(particlePOP, 'particle_emit')
dust_emit.inputConnectors[0].connect(dust_src)
dust_emit.par.maxparticles = 10000
dust_emit.par.birthrate = 2000
dust_emit.par.life = 4
dust_emit.par.initvelocityx, dust_emit.par.initvelocityy, dust_emit.par.initvelocityz = 0, 0.3, 0
dust_emit.par.damping = 0.02
dust_flow = dust.create(noisePOP, 'noise_flow')
# hands: Force Radial POPs in the particle feedback loop (emit -> hand0 -> hand1 -> loop -> emit)
HS = "op('/project1/emotion/hands_smooth')"
# dust camera at z=6; TouchDesigner's fov 45 is horizontal: half the screen height = that x H/W
HALF_H = "(6 * math.tan(math.radians(22.5)) * %r)" % (H / W)
# the body: where the silhouette moves most (Script CHOP below) -> BODY_FORCES more forces
BODY_CODE = """
import numpy as np
N = %(n)d
GRID_W, GRID_H = 12, 9
state = {'prev': None, 'energy': None}

def onSetupParameters(scriptOp):
    return

def onPulse(par):
    return

def onCook(scriptOp):
    m = op('/project1/emotion/silhouette_code').module.state['img'][..., 0].copy()   # rows go up
    if state['prev'] is None or state['prev'].shape != m.shape:
        state['prev'], state['energy'] = m.copy(), np.zeros_like(m)
    e = state['energy']
    e *= 0.85                                   # movement fades in ~0.3 s
    e += np.abs(m - state['prev']) * 4
    state['prev'] = m
    h, w = m.shape
    bh, bw = h // GRID_H, w // GRID_W
    cells = e[:bh * GRID_H, :bw * GRID_W].reshape(GRID_H, bh, GRID_W, bw).mean(axis=(1, 3)).ravel()
    best = np.argsort(cells)[::-1][:N]
    scriptOp.clear()
    scriptOp.numSamples = 1
    for k, idx in enumerate(best):
        row, col = divmod(int(idx), GRID_W)
        strength = float(min(1.0, cells[idx]))
        scriptOp.appendChan('b%%dx' %% k)[0] = (col + 0.5) / GRID_W
        scriptOp.appendChan('b%%dy' %% k)[0] = 1 - (row + 0.5) / GRID_H    # y down, like the hands
        scriptOp.appendChan('b%%ds' %% k)[0] = strength if strength > 0.05 else 0.0
    return
""" % dict(n=BODY_FORCES)
body_code = orb.create(textDAT, 'body_motion_code')
body_code.text = BODY_CODE
body_motion = orb.create(scriptCHOP, 'body_motion')
body_motion.par.callbacks = body_code
BM = "op('%s')" % body_motion.path
hand_forces = []
prev = dust_emit
for i in range(BODY_FORCES):
    f = dust.create(forceradialPOP, 'body%d' % i)
    f.inputConnectors[0].connect(prev)
    f.par.posx.expr = "(%s['b%dx'] - 0.5) * 2 * %s * %r / (%s)" % (BM, i, HALF_H, W / H, SCALE)
    f.par.posy.expr = "(0.5 - %s['b%dy']) * 2 * %s / (%s) + %r" % (BM, i, HALF_H, SCALE, DUST_DROP)
    f.par.posz = 0
    f.par.directionx, f.par.directiony, f.par.directionz = 0, 0, 1
    f.par.falloffradius = BODY_REACH
    on = "%s['dance'] * %s['b%ds']" % (M, BM, i)
    f.par.radial = True
    f.par.radialstrength.expr = "%r * %s" % (BODY_PUSH, on)
    f.par.spiral = True
    f.par.spiralstrength.expr = "%r * %s * (1 if %d %% 2 else -1)" % (BODY_SWIRL, on, i)   # both ways
    f.par.globforcemult = 0
    f.par.windspeedmult = 0
    hand_forces.append(f)
    prev = f
for i in range(2):
    f = dust.create(forceradialPOP, 'hand%d' % i)
    f.inputConnectors[0].connect(prev)
    # hand position (0-1 on screen, y down) -> the particles' own space (scaled, moved down)
    f.par.posx.expr = "(%s['h%dx'] - 0.5) * 2 * %s * %r / (%s)" % (HS, i, HALF_H, W / H, SCALE)
    f.par.posy.expr = "(0.5 - %s['h%dy']) * 2 * %s / (%s) + %r" % (HS, i, HALF_H, SCALE, DUST_DROP)
    f.par.posz = 0
    f.par.directionx, f.par.directiony, f.par.directionz = 0, 0, 1   # swirl in the screen plane
    f.par.falloffradius = HAND_REACH
    on = "%s['dance'] * (%s['n'] > %d)" % (M, HS, i)
    speed = "min(1, math.hypot(%s['h%dvx'], %s['h%dvy']) / 1.5)" % (HS, i, HS, i)
    f.par.radial = True
    f.par.radialstrength.expr = "%r * %s * (0.4 + 0.6 * %s)" % (HAND_PUSH, on, speed)
    f.par.spiral = True
    f.par.spiralstrength.expr = "%r * %s" % (HAND_SWIRL, on)
    f.par.globforcemult = 0     # no gravity / wind: only the hands
    f.par.windspeedmult = 0
    hand_forces.append(f)
    prev = f
dust_loop = dust.create(nullPOP, 'loop')
dust_loop.inputConnectors[0].connect(prev)
dust_emit.par.targetpop = dust_loop
dust_flow.inputConnectors[0].connect(dust_loop)
dust_flow.par.amp0.expr = "%r + %r * %s" % (FLOW_NOISE, FLOW_KICK, KICK)
dust_flow.par.t4d.expr = 'absTime.seconds * 0.2'
dust_out = dust.create(nullPOP, 'null_out')
dust_out.inputConnectors[0].connect(dust_flow)
dust_out.render = dust_out.display = True
dust.par.material = dust_mat
dust.par.scale.expr = SCALE
# the particles drift up ~1 unit in their 4 s: start them lower so the cloud sits in the middle
dust.par.ty.expr = "-%r * %s" % (DUST_DROP, SCALE)
cam = orb.create(cameraCOMP, 'cam')
cam.par.tz = 6
dust_render = orb.create(renderTOP, 'dust_render')
dust_render.par.camera = cam
dust_render.par.geometry = dust.name

for r in (lines_render, dust_render):
    r.par.outputresolution = 'custom'
    r.par.resolutionw, r.par.resolutionh = W, H
    r.par.bgcolora = 0
render = orb.create(compositeTOP, 'render')   # lines + particles
render.par.operand = 'add'
render.inputConnectors[0].connect(lines_render)
render.inputConnectors[1].connect(dust_render)

# (the earlier ball of lights - sphere/ripple/dance/geo - is still built but not drawn)
for i, node in enumerate((sphere, scatter, spin, ripple, points, dance_code, dance, texture, mat, geo)):
    node.nodeX, node.nodeY = i * 180, 400
for i, node in enumerate((song_in, analysis_box, kick_pick, kick_range, kick_filter, kick)):
    node.nodeX, node.nodeY = i * 180, 200
for i, node in enumerate((wire_sphere, wire_ripple, wire_mat, lines, lines_cam, lines_light, lines_render, render)):
    node.nodeX, node.nodeY = i * 180, 0
for i, node in enumerate((dust_mat, dust, cam, dust_render)):
    node.nodeX, node.nodeY = i * 180, -200
for i, node in enumerate([dust_src, dust_emit] + hand_forces + [dust_loop, dust_flow, dust_out]):
    node.nodeX, node.nodeY = i * 180, 0
orb_image = place(base.create(selectTOP, 'orb_image'), 600, 200)
orb_image.par.top = render.path
particles_in = place(base.create(levelTOP, 'orb_shown'), 800, 200)   # hidden while a line is showing
particles_in.par.opacity.expr = SHOW_PICTURE
particles_in.par.brightness1.expr = SHOW_PICTURE
particles_in.inputConnectors[0].connect(orb_image)
# bloom (the friend's settings): bright lights and lines bleed softly into the dark
glow = place(base.create(bloomTOP, 'bloom'), 600, 350)
for k, v in BLOOM.items():
    setattr(glow.par, k, v)
glow.par.output = 'inputplusbloom'
# his screen (out1) shows the particle render straight, without bloom; True = the same here
NO_BLOOM = True
glow.bypass = NO_BLOOM
glow.inputConnectors[0].connect(particles_in)
# opaque black underneath, so the window and saved images are black, not transparent
background = place(base.create(constantTOP, 'background'), 400, 500)
background.par.colorr, background.par.colorg, background.par.colorb, background.par.alpha = 0, 0, 0, 1
background.par.outputresolution = 'custom'
background.par.resolutionw, background.par.resolutionh = W, H
# --- where your hands are: a light at each hand with a fading afterimage -------
# so visitors can see where they are touching the ball (bloom only, like the dance)
# the tracker sends ~30 positions a second; glide between them so the trail is one smooth line
hands_smooth = place(base.create(lagCHOP, 'hands_smooth'), 200, -650)
hands_smooth.par.lag1 = hands_smooth.par.lag2 = 0.06
hands_smooth.inputConnectors[0].connect(hands)
HANDS_OP, MIX_OP = "op('%s')" % hands_smooth.path, "op('%s')" % mix_smooth.path
marks = []
for i in range(2):
    mark = place(base.create(circleTOP, 'hand%d' % i), 0, 800 + i * 150)
    mark.par.outputresolution = 'custom'
    mark.par.resolutionw, mark.par.resolutionh = W, H
    mark.par.radiusx.expr = mark.par.radiusy.expr = "%r * (1 - 0.45 * %s['h%dp'])" % (HAND_DOT, HANDS_OP, i)
    mark.par.softness = HAND_DOT * 0.8
    mark.par.centerunit = 'fraction'          # (0, 0) = middle of the screen
    mark.par.centerx.expr = "%s['h%dx'] - 0.5" % (HANDS_OP, i)
    mark.par.centery.expr = "0.5 - %s['h%dy']" % (HANDS_OP, i)
    for c in 'rgb':                           # the emotion colour, but whiter, so it stands out
        getattr(mark.par, 'fillcolor' + c).expr = "0.6 + 0.4 * %s['%s']" % (C, c)
    mark.par.fillalpha.expr = "%s['dance'] * (%s['n'] > %d) * %s" % (MIX_OP, HANDS_OP, i, SHOW_PICTURE)
    mark.par.bgalpha = 0
    mark.par.borderwidth = 0
    marks.append(mark)
hand_marks = composite('hand_marks', 200, 875, 'add', marks)
# afterimage: last frame, a bit dimmer, under this frame's marks (feedback loop)
trail_prev = place(base.create(feedbackTOP, 'trail_prev'), 400, 950)
trail_prev.inputConnectors[0].connect(hand_marks)
trail_fade = place(base.create(levelTOP, 'trail_fade'), 600, 950)
trail_fade.par.brightness1 = TRAIL_KEEP
trail_fade.par.opacity = TRAIL_KEEP
trail_fade.inputConnectors[0].connect(trail_prev)
hand_trail = composite('hand_trail', 800, 875, 'brightest', (hand_marks, trail_fade))
trail_prev.par.top = hand_trail
# float pixels: in 8-bit a dim trail gets stuck (x 0.955 rounds back up) and never fades away
for top in (hand_marks, trail_prev, trail_fade, hand_trail):
    top.par.format = 'rgba16float'

# --- the visitor's silhouette: Pi camera mask -> soft outline in the emotion colour + afterimage
SIL_CODE = """
import socket, struct, sys
import numpy as np
PORT = %d
state = {'img': np.zeros((72, 96, 4), np.float32), 'target': None, 't': -10.0}
GLIDE = 0.25   # per frame: the mask arrives ~12 times a second, glide between them (no steps)

def get_sock():
    # kept on the sys module, not in operator storage: storage is saved with the .toe and a
    # socket can't be saved
    s = getattr(sys, 'flower_silhouette_sock', None)
    if s is None:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(('0.0.0.0', PORT))
        s.setblocking(False)
        sys.flower_silhouette_sock = s
    return s

def onSetupParameters(scriptOp):
    return

def onPulse(par):
    return

def onCook(scriptOp):
    last = None
    try:
        sock = get_sock()
        while True:
            last = sock.recvfrom(65536)[0]
    except OSError:
        pass        # nothing more waiting
    now = absTime.seconds
    if last and last[:4] == b'MSK1':
        w, h = struct.unpack('<HH', last[4:8])
        if len(last) >= 8 + w * h:
            m = np.frombuffer(last[8:8 + w * h], np.uint8).reshape(h, w)[::-1] / 255.0   # TD rows go up
            state['target'], state['t'] = m.astype(np.float32), now
    if now - state['t'] > 1.0:             # the camera stopped: no silhouette
        state['target'] = None
    img = state['img']
    target = state['target']
    if target is None or target.shape != img.shape[:2]:
        target = np.zeros(img.shape[:2], np.float32) if target is None else target
        if target.shape != img.shape[:2]:
            img = state['img'] = np.zeros(target.shape + (4,), np.float32)
    img[..., 0] += GLIDE * (target - img[..., 0])
    img[..., 1] = img[..., 2] = img[..., 0]
    img[..., 3] = 1
    scriptOp.copyNumpyArray(np.ascontiguousarray(img))
""" % SIL_PORT
import sys
for old_sock in (getattr(sys, 'flower_silhouette_sock', None),            # a rebuild: free the port
                 op('/').fetch('silhouette_sock', None, search=False)):   # (older versions kept it here)
    if old_sock is not None:
        old_sock.close()
sys.flower_silhouette_sock = None
op('/').unstore('silhouette_sock')
sil_code = place(base.create(textDAT, 'silhouette_code'), 0, 1200)
sil_code.text = SIL_CODE
sil_in = place(base.create(scriptTOP, 'silhouette_in'), 200, 1200)
sil_in.par.callbacks = sil_code
sil_tick = place(base.create(executeDAT, 'silhouette_tick'), 200, 1350)   # read the newest mask every frame
sil_tick.text = ("def onFrameStart(frame):\n" +
                 "".join("    op('%s').cook(force=True)\n" % o.path for o in (sil_in, body_motion, wire_touch)) +
                 "    return\n")
sil_tick.par.framestart = True
sil_big = place(base.create(fitTOP, 'silhouette_big'), 400, 1200)
sil_big.par.outputresolution = 'custom'
sil_big.par.resolutionw, sil_big.par.resolutionh = W, H
sil_big.par.fit = 'fill'
sil_big.par.inputfiltertype = 'linear'   # smooth enlarging, not blocks
sil_big.inputConnectors[0].connect(sil_in)
sil_soft = place(base.create(blurTOP, 'silhouette_soft'), 600, 1200)
sil_soft.par.size = SIL_SOFT
sil_soft.inputConnectors[0].connect(sil_big)
sil_edge = place(base.create(edgeTOP, 'silhouette_edge'), 800, 1150)
sil_edge.inputConnectors[0].connect(sil_soft)
sil_line = place(base.create(levelTOP, 'silhouette_line'), 1000, 1150)
sil_line.par.brightness1 = SIL_OUTLINE * 4      # the edge of a soft mask is faint: lift it
sil_line.par.gamma1 = 1.8                       # keep only the middle of the edge: a thinner line
sil_line.inputConnectors[0].connect(sil_edge)
sil_fill = place(base.create(levelTOP, 'silhouette_fill'), 1000, 1275)
sil_fill.par.brightness1 = SIL_FILL
sil_fill.inputConnectors[0].connect(sil_soft)
sil_both = composite('silhouette_both', 1200, 1200, 'add', (sil_line, sil_fill))
sil_tint = place(base.create(constantTOP, 'silhouette_colour'), 1200, 1350)
sil_tint.par.outputresolution = 'custom'
sil_tint.par.resolutionw, sil_tint.par.resolutionh = W, H
for c in 'rgb':                    # the emotion colour, but whiter, like the hand lights
    getattr(sil_tint.par, 'color' + c).expr = "0.55 + 0.45 * %s['%s']" % (C, c)
sil_coloured = composite('silhouette_coloured', 1400, 1200, 'multiply', (sil_both, sil_tint))
sil_shown = place(base.create(levelTOP, 'silhouette_shown'), 1600, 1200)   # bloom only, after the words
sil_shown.par.brightness1.expr = "%s['dance'] * %s" % (MIX_OP, SHOW_PICTURE)
sil_shown.inputConnectors[0].connect(sil_coloured)
sil_prev = place(base.create(feedbackTOP, 'silhouette_prev'), 1600, 1350)
sil_prev.inputConnectors[0].connect(sil_shown)
sil_fade = place(base.create(levelTOP, 'silhouette_fade'), 1800, 1350)
sil_fade.par.brightness1 = SIL_KEEP
sil_fade.inputConnectors[0].connect(sil_prev)
sil_trail = composite('silhouette_trail', 1800, 1200, 'brightest', (sil_shown, sil_fade))
sil_prev.par.top = sil_trail
for top in (sil_shown, sil_prev, sil_fade, sil_trail):
    top.par.format = 'rgba16float'

scene = composite('scene', 800, 350, 'add', (background, sil_trail, glow, hand_trail))

# a soft dark cloud behind the words, so they stay readable over the lights
words = composite('words', 600, -100, 'add', (prompt_text, transcript_text))
shadow_blur = place(base.create(blurTOP, 'shadow_blur'), 800, -250)
shadow_blur.par.size = SHADOW_SIZE
shadow_blur.inputConnectors[0].connect(words)
shadow = place(base.create(levelTOP, 'shadow'), 1000, -250)
shadow.par.brightness1 = SHADOW_STRENGTH
shadow.inputConnectors[0].connect(shadow_blur)
darker = composite('scene_darker', 1000, 350, 'subtract', (scene, shadow))
# background again: the subtract above leaves the alpha below 1 around the words
display = composite('display_mix', 1200, 0, 'add', (background, darker, words))
display_out = place(base.create(nullTOP, 'display'), 1400, 0)
display_out.inputConnectors[0].connect(display)

window = place(base.create(windowCOMP, 'window'), 1600, 0)
# with projection mapping (td_setup_mapping.py) the window shows the mapped picture instead
window.par.winop = ('/project1/mapping/out' if op('/project1/mapping/out') is not None
                    else display_out.path)
window.par.title = 'flower'
# full screen, no border, on the projector: the first display that isn't the Mac's own screen
window.par.justifyoffsetto = 'specifydisplay'
window.par.display = next((m.index for m in monitors if not m.isPrimary), 0)
window.par.size = 'fill'
window.par.borders = False
window.par.alwaysontop = True

# --- music follows the mix ------------------------------------------------------
song = music.op('song')
song.par.playmode = 'sequential'
song.par.volume.expr = "%s['volume'] * %s" % (M, SHOW_PICTURE)   # music arrives with the picture

# music levels -> brain (it decides the flower's light and petals now)
to_pi = music.op('to_pi')
if to_pi is not None:
    to_pi.par.netaddress, to_pi.par.port = BRAIN

# --- OSC in + what each message does -----------------------------------------
CALLBACKS = '''
EMOTIONS = %r
STATES = %r
MIX = %r
SONGS = %r

def setv(key, value):
    op('status')[key, 1] = value

def colours(name):
    e = EMOTIONS.get(name, EMOTIONS['none'])
    c = op('orb_color')
    for i, v in enumerate(e['color']):
        setattr(c.par, 'const%%dvalue' %% i, v)

def show_prompt(text):
    t = op('prompt_text')
    if text != t.par.text.eval():
        t.par.text = text
        op('text_times').par.const0value = absTime.seconds if text else -1000

def apply_mix():
    state = op('status')['state', 1].val
    emotion = op('status')['emotion', 1].val
    values = list(STATES.get(state, STATES['idle']))
    e = EMOTIONS.get(emotion, EMOTIONS['none'])
    if state == 'bloom':
        intensity = float(op('status')['intensity', 1].val or 0)
        values[0] = 0.7 + 0.3 * intensity
        values[1], values[2], values[3] = e['size'], e['pulse'] * (0.6 + 0.4 * intensity), e['wobble']
    # words only at the start: the greeting appears in greet and stays through listen
    # (it fades when the visitor starts talking); no words from process on
    if state == 'greet':
        show_prompt(op('status')['prompt', 1].val)
    elif state != 'listen':
        show_prompt('')
        op('transcript_text').par.text = ''
        op('text_times').par.const1value = -1000
    m = op('mix')
    for i, v in enumerate(values):
        setattr(m.par, 'const%%dvalue' %% i, v)

def onReceiveOSC(dat, rowIndex, message, bytes, timeStamp, address, args, peer):
    key = address.strip('/').split('/')[-1]
    if not args:
        return
    if key == 'state':
        setv('state', args[0])
        if args[0] != 'listen':
            op('voice').par.const0value = 0
        apply_mix()
    elif key == 'prompt':
        setv('prompt', args[0])
        apply_mix()
    elif key == 'transcript':
        setv('transcript', args[0])
        if op('status')['state', 1].val != 'listen':
            return                      # words only while listening
        t = op('transcript_text')
        if args[0] and not t.par.text.eval().strip():
            op('text_times').par.const1value = absTime.seconds   # their first words: fade in
        t.par.text = ('"' + args[0] + '"') if args[0] else ''
    elif key == 'emotion':
        name = str(args[0])
        setv('emotion', name)
        setv('intensity', args[1] if len(args) > 1 else 0)
        colours(name)
        if SONGS.get(name):
            import random
            song = op('/project1/music/song')
            song.par.file = random.choice(SONGS[name])      # a different track of this mood each time
            song.par.cuepulse.pulse()   # start the song from the beginning
        apply_mix()
    elif key == 'voice':
        setv('voice', round(float(args[0]), 3))
        op('voice').par.const0value = float(args[0])
    elif key == 'hands':
        h = op('hands')
        for i, v in enumerate(args[:11]):
            setattr(h.par, 'const%%dvalue' %% i, float(v))
    elif key == 'level':
        setv('level', round(float(args[0]), 3))
    elif key == 'petals':
        setv('petals', round(float(args[0]), 3))
    return
''' % (EMOTIONS, STATES, MIX, {e: song_list(e) for e in EMOTIONS if e != 'none'})

callbacks = place(base.create(textDAT, 'osc_callbacks'), 0, 200)
callbacks.text = CALLBACKS
from_brain = place(base.create(oscinDAT, 'from_brain'), 200, 200)
from_brain.par.port = PORT_IN
from_brain.par.callbacks = callbacks

try:
    ui.panes.current.owner = base
except Exception:
    pass


def report():
    print('emotion screen ready: OSC in :%d, music levels -> brain %s:%d' % (PORT_IN, BRAIN[0], BRAIN[1]))
    print('  display:', display_out.path, '%dx%d' % (display_out.width, display_out.height),
          '| ball lights:', points.numSamples)
    print('  music:', {e: len(song_list(e)) for e in EMOTIONS if e != 'none'}, 'tracks')
    print('  now start flower_brain.py; press Open on /project1/emotion/window for a full window')


run(report, delayFrames=20)
