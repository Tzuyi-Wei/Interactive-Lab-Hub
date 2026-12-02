# Music -> particles + flower lights (+ petals) in TouchDesigner.
# Run inside TouchDesigner (Dialogs > Textport and DATs), paste this line:
#   exec(open('/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/td_setup_music.py').read())
# Running it again rebuilds /project1/music from scratch.
#
# Inside /project1/music:
#   song       Audio File In    plays SONG (change its File parameter to use your own music)
#   speaker    Audio Device Out so you hear it
#   analysis   own analysis: low (bass loudness) and kick (sudden bass jump)
#   bulb       ch1 (the only light installed now): follows the bass up to BASS_LEVEL,
#              and every kick flashes it to full, fading in 0.3 s
#                kick = kick flash, bass = bass level, bulb = max(kick, bass)
#   stamen     low   -> follows the bass, 0.15 s    (stamen light, ch2, not installed yet)
#   open       low   -> very slow (2-3 s), 0.1-0.8  (petals: slow breathing, never every beat)
#   levels     the three channels together
#   to_pi      OSC Out -> Pi port 7000  (/bulb /stamen /open)
#   particles  Palette particlesGpu: more bass = more particles, kick = turbulence burst
#   screen     the particle image (open its viewer, or later send it to a projector window)
#
# Pi side (ssh pi@alison.local, cd ~/flower/code), lights only:  ../.venv/bin/python flower_osc.py lights
# Pi side, lights + petals:                                       ../.venv/bin/python flower_osc.py

PI_HOST = 'alison.local'   # the Pi (friend's Pi 5); its IP changes, so look it up each run
import socket
try:
    PI_IP = socket.gethostbyname(PI_HOST)
except OSError:
    PI_IP = PI_HOST
    print('could not find %s - is the Mac on the same Wi-Fi as the Pi?' % PI_HOST)
PORT = 7000
import os

TFS = '/Applications/TouchDesigner.app/Contents/Resources/tfs'   # where they are on this Mac


def find(*candidates):
    for path in candidates:
        if path and os.path.exists(path):
            return path
    raise FileNotFoundError('not found, tried: ' + ', '.join(c for c in candidates if c))


def palette_tox(name):
    return find(app.paletteFolder + '/Tools/' + name, app.samplesFolder + '/Palette/Tools/' + name,
                TFS + '/Samples/Palette/Tools/' + name)


SONG = find(app.samplesFolder + '/Audio/JeremyCaulfield_www.dumb-unit.com.mp3',
            TFS + '/Samples/Audio/JeremyCaulfield_www.dumb-unit.com.mp3')

# tune these after listening
STAMEN_GAIN = 1.5     # bass -> lights
BASS_LEVEL = 0.6      # ch1 brightness from the bass alone; a kick flashes it to 1
BASS_HZ = 150         # below this counts as bass
BASS_NORM = 4.0       # bass loudness -> 0-1 (raise if 'low' stays small, lower if stuck at 1)
KICK_GAIN = 6.0       # how strongly a sudden bass jump counts as a kick
OPEN_GAIN = 1.2       # bass -> petals
OPEN_RANGE = (0.1, 0.8)   # petals never fully closed / fully open while music plays
BIRTH_MIN, BIRTH_MAX = 8, 80         # new light points per frame, quiet -> loud bass

root = op('/project1')
old = root.op('music')
if old:
    old.destroy()
base = root.create(baseCOMP, 'music')

# the earlier slider setup would fight with this one over the same Pi port
slider_out = op('/project1/flower/to_pi')
if slider_out:
    slider_out.par.active = False
    print('turned off /project1/flower/to_pi (sliders) so only the music drives the Pi')


def place(node, x, y):
    node.nodeX, node.nodeY = x, y
    node.viewer = True
    return node


# --- audio in ---------------------------------------------------------------
song = place(base.create(audiofileinCHOP, 'song'), 0, 0)
song.par.file = SONG
song.par.play = True
song.par.repeat = 'on'

speaker = place(base.create(audiodeviceoutCHOP, 'speaker'), 200, 200)
speaker.inputConnectors[0].connect(song)

# own bass / kick analysis with built-in CHOPs (the palette audioAnalysis comes in
# without input connectors when loaded from a script, so it cannot be wired)
def math_node(name, x, y, inputs, **pars):
    m = place(base.create(mathCHOP, name), x, y)
    for k, v in pars.items():
        setattr(m.par, k, v)
    for i in inputs:
        i.outputConnectors[0].connect(m)
    return m


def lag_node(name, x, y, src, up, down):
    l = place(base.create(lagCHOP, name), x, y)
    l.par.lag1, l.par.lag2 = up, down
    l.inputConnectors[0].connect(src)
    return l


bass_filter = place(base.create(audiofilterCHOP, 'bass_filter'), 200, 0)
bass_filter.par.filter = 'lowpass'
bass_filter.par.units = 'frequency'
bass_filter.par.cutofffrequency = BASS_HZ
bass_filter.inputConnectors[0].connect(song)

bass_rms = place(base.create(analyzeCHOP, 'bass_rms'), 200, -150)
bass_rms.par.function = 'rmspower'
bass_rms.inputConnectors[0].connect(bass_filter)

# left + right -> one channel 'low', scaled so loud bass is about 1
low = math_node('low', 200, -300, [bass_rms], chanop='avg', gain=BASS_NORM,
                commonrenamefrom='*', commonrenameto='low')
# kick = sudden jump of the bass: fast follower minus slow follower
low_fast = lag_node('low_fast', 0, -450, low, 0.0, 0.05)
low_slow = lag_node('low_slow', 200, -450, low, 0.4, 0.4)
kick_raw = math_node('kick_raw', 0, -600, [low_fast, low_slow], chopop='sub', gain=KICK_GAIN,
                     commonrenamefrom='*', commonrenameto='kick')

analysis = place(base.create(mergeCHOP, 'analysis_merge'), 200, -600)
low.outputConnectors[0].connect(analysis)
kick_raw.outputConnectors[0].connect(analysis)
analysis_out = place(base.create(nullCHOP, 'analysis'), 200, -750)
analysis_out.inputConnectors[0].connect(analysis)
analysis = analysis_out


# --- one chain per value sent to the Pi ------------------------------------
def chain(name, pattern, y, lag_up, lag_down, gain=1.0, out_range=(0.0, 1.0)):
    sel = place(base.create(selectCHOP, name + '_pick'), 400, y)
    sel.inputConnectors[0].connect(analysis)
    sel.par.channames = pattern
    sel.par.renamefrom = '*'
    sel.par.renameto = name

    lag = place(base.create(lagCHOP, name + '_lag'), 600, y)
    lag.par.lag1, lag.par.lag2 = lag_up, lag_down
    lag.inputConnectors[0].connect(sel)

    math = place(base.create(mathCHOP, name + '_scale'), 800, y)
    math.par.gain = gain
    math.par.fromrange1, math.par.fromrange2 = 0, 1
    math.par.torange1, math.par.torange2 = out_range
    math.inputConnectors[0].connect(lag)

    limit = place(base.create(limitCHOP, name), 1000, y)
    limit.par.type = 'clamp'
    limit.par.min, limit.par.max = 0, 1
    limit.inputConnectors[0].connect(math)
    return limit


kick = chain('kick', '*ick*', 300, 0.0, 0.3)        # kick / Kick / kickdetection
bass = chain('bass', '*ow', 150, 0.05, 0.15, STAMEN_GAIN, (0.0, BASS_LEVEL))   # low / Low
bulb = place(base.create(mathCHOP, 'bulb'), 1100, 225)
bulb.par.chopop = 'max'
bulb.par.commonrenamefrom = '*'
bulb.par.commonrenameto = 'bulb'
kick.outputConnectors[0].connect(bulb)
bass.outputConnectors[0].connect(bulb)
stamen = chain('stamen', '*ow', -150, 0.05, 0.15, STAMEN_GAIN)   # low / Low
open_ = chain('open', '*ow', -300, 2.0, 3.0, OPEN_GAIN, OPEN_RANGE)

levels = place(base.create(mergeCHOP, 'merge'), 1200, -150)
for c in (bulb, stamen, open_):
    c.outputConnectors[0].connect(levels)   # output.connect appends a new input on the merge
null = place(base.create(nullCHOP, 'levels'), 1400, -150)
null.inputConnectors[0].connect(levels)

to_pi = place(base.create(oscoutCHOP, 'to_pi'), 1600, -150)
to_pi.par.netaddress = PI_IP
to_pi.par.port = PORT
to_pi.inputConnectors[0].connect(null)

# --- particles --------------------------------------------------------------
particles = base.loadTox(palette_tox('particlesGpu.tox'))
if particles is None:
    raise RuntimeError('could not load particlesGpu.tox')
particles.name = 'particles'
place(particles, 1200, -500)
# the palette file is a wrapper (help, icon, particlesGpu): the real component is inside
engine = particles.op('particlesGpu') or particles
L = "op('/project1/music/levels')"
# "light particles": small soft glowing dots drifting slowly upward, fading in and out
# (the palette default is falling leaves in a box)
PARTICLE_VALUES = {
    'Create': 'perFrame', 'Colortype': 'random',
    'Color1r': 1.0, 'Color1g': 0.55, 'Color1b': 0.75,     # pink
    'Color2r': 0.55, 'Color2g': 0.75, 'Color2b': 1.0,     # light blue
    'Texture': 'circle', 'Material': 'constant',          # round dots, unlit = they glow
    'Compositing': 'nodepth', 'Alphathreshold': 0.01,     # keep the soft edges of each dot
    'Displaybounds': False, 'Displayextraforces': False,  # no blue box
    'Sizetype': 'random', 'Particlesizemin': 0.3, 'Particlesizemax': 1.2,
    'Lifetype': 'random', 'Life': 5.0, 'Lifemax': 12.0,
    'Fadein': 0.3, 'Fadeout': 0.3,
    'Externalx': 0.0, 'Externaly': 0.25, 'Externalz': 0.0, 'Externalmag': 0.3,   # float up, not fall
    'Drag': 1.5, 'Rotationtype': 'none',
    'Shape': 'box', 'Shapesizex': 30.0, 'Shapesizey': 18.0, 'Shapesizez': 8.0,   # fills the whole screen
    'Tx': 0.0, 'Ty': -1.0, 'Tz': 0.0,
    'Limitposx': 20.0, 'Limitposy': 14.0, 'Limitposz': 8.0,       # default +-4 kills dots outside the middle
    'Limitnegx': -20.0, 'Limitnegy': -14.0, 'Limitnegz': -8.0,
}
PARTICLE_EXPRS = {'Birth': "%d + %d * %s['stamen']" % (BIRTH_MIN, BIRTH_MAX - BIRTH_MIN, L),
                  'Turbmag': "0.3 + 3 * op('/project1/music/kick')['kick']"}

# the particle image comes from the component's own Out TOP (no wiring needed)
screen = place(base.create(selectTOP, 'screen'), 1400, -500)


def custom_pars(comp):
    return {p.name.lower(): p for p in comp.customPars}


def setup_particles(tries=0):
    # a palette component loaded from a script gets its parameters a few frames later
    pars = custom_pars(engine)
    if 'birth' not in pars:
        if tries < 40:
            run(setup_particles, tries + 1, delayFrames=5)
        else:
            print('particles: no Birth parameter. Its parameters are:', sorted(pars) or 'none',
                  '- tell Claude this list')
        return
    for name, value in PARTICLE_VALUES.items():
        if name.lower() in pars:
            try:
                pars[name.lower()].val = value
            except Exception as e:
                print('particles: could not set', name, e)
        else:
            print('particles: no parameter', name)
    for name, expr in PARTICLE_EXPRS.items():
        if name.lower() in pars:
            pars[name.lower()].expr = expr
        else:
            print('particles: no parameter', name)
    camera = engine.op('camera')
    if camera is not None:
        # the palette camera has a saved pre-transform that looks at the dots from behind and
        # to the side (one half of the screen empty): look straight at them instead
        camera.par.pxform = False
        camera.par.tx, camera.par.ty, camera.par.tz = 0, 0, 18
        camera.par.rx, camera.par.ry, camera.par.rz = 0, 0, 0
    outs = sorted(engine.findChildren(type=outTOP, depth=1), key=lambda o: o.name)
    if outs:
        screen.par.top = outs[0].path
        print('particles ready:', screen.path, '<-', outs[0].path)
    else:
        print('particles: no Out TOP found inside, look at the particles node viewer instead')


setup_particles()

try:
    ui.panes.current.owner = base
except Exception:
    pass


def report():
    print('analysis channels now:', {c.name: round(c.eval(), 3) for c in analysis.chans()})
    print('song playing:', song.par.play.eval(), ' sent to Pi now:', {c.name: round(c.eval(), 3) for c in null.chans()})
    for c in (kick, bass, stamen, open_):
        print('  %-6s from %-28s -> %s' % (c.name, c.parent().op(c.name + '_pick').par.channames.eval(),
                                          'OK' if c.chans() else 'NO CHANNEL - tell Claude the list above'))
    print('music ready: song -> analysis -> bulb/stamen/open -> %s:%d, particles -> %s' % (PI_IP, PORT, screen.path))


run(report, delayFrames=30)   # let the song and analysis cook first
