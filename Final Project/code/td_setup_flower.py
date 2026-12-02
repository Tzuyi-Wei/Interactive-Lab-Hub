# Builds the TouchDesigner side of the flower: sliders -> smoothing -> OSC to the Pi.
# Run once inside TouchDesigner (Dialogs > Textport and DATs), paste this line:
#   exec(open('/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/td_setup_flower.py').read())
# Running it again rebuilds /project1/flower from scratch.
#
# Result, inside /project1/flower:
#   controls (Constant CHOP)  open, light: drag these 0-1
#   smooth   (Lag CHOP)       0.3 s smoothing so the petals move softly
#   to_pi    (OSC Out CHOP)   sends /open and /light to the Pi, port 7000
# Change the Pi's IP later on to_pi > Network Address.

PI_HOST = 'alison.local'   # the Pi (friend's Pi 5); its IP changes, so look it up each run
import socket
try:
    PI_IP = socket.gethostbyname(PI_HOST)
except OSError:
    PI_IP = PI_HOST
    print('could not find %s - is the Mac on the same Wi-Fi as the Pi?' % PI_HOST)
PORT = 7000
SMOOTH_SECONDS = 0.3

root = op('/project1')
old = root.op('flower')
if old:
    old.destroy()
base = root.create(baseCOMP, 'flower')

controls = base.create(constantCHOP, 'controls')
controls.seq.const.numBlocks = 2
controls.par.const0name = 'open'
controls.par.const0value = 0
controls.par.const1name = 'light'
controls.par.const1value = 0

smooth = base.create(lagCHOP, 'smooth')
smooth.par.lag1 = SMOOTH_SECONDS
smooth.par.lag2 = SMOOTH_SECONDS
smooth.inputConnectors[0].connect(controls)

to_pi = base.create(oscoutCHOP, 'to_pi')
to_pi.par.netaddress = PI_IP
to_pi.par.port = PORT
to_pi.inputConnectors[0].connect(smooth)

for i, node in enumerate((controls, smooth, to_pi)):
    node.nodeX, node.nodeY = i * 200, 0
    node.viewer = True

try:
    ui.panes.current.owner = base      # jump into the new network
    controls.current = True
except Exception:
    pass

print('flower OSC ready: %s -> %s -> %s (%s:%d)' % (controls.path, smooth.path, to_pi.path, PI_IP, PORT))
print('channels:', [c.name for c in smooth.chans()])
