# Development helper: lets Claude (on this same Mac) run small Python snippets inside
# TouchDesigner and save the screen as an image, to tune the visuals without copy/paste.
# Only messages from this Mac (127.0.0.1) are accepted. Delete /project1/dev_bridge to turn it off.
# Run once in the Textport:
#   exec(open('/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/td_dev_bridge.py').read())
PORT = 7002
RESULT = '/private/tmp/claude-501/-Users-weiziyi-Documents-InteractiveLab/cd3e35a8-9bc1-4f97-ad8f-ca49e68aad8f/scratchpad/td_result.txt'

root = op('/project1')
old = root.op('dev_bridge')
if old:
    old.destroy()
base = root.create(baseCOMP, 'dev_bridge')
base.nodeX, base.nodeY = 0, -600

CALLBACKS = '''
import io, contextlib, traceback
RESULT = %r

def onReceiveOSC(dat, rowIndex, message, bytes, timeStamp, address, args, peer):
    if peer.address not in ('127.0.0.1', 'localhost', '::1') or address != '/exec' or not args:
        return
    code, tag = args[0], (args[1] if len(args) > 1 else '')
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(code, {'op': op, 'run': run, 'app': app, 'project': project, 'absTime': absTime})
    except Exception:
        out.write(traceback.format_exc())
    with open(RESULT, 'w') as f:
        f.write(str(tag) + chr(10) + out.getvalue())
    return
''' % RESULT

cb = base.create(textDAT, 'callbacks')
cb.text = CALLBACKS
osc = base.create(oscinDAT, 'osc_in')
osc.par.port = PORT
osc.par.callbacks = cb
print('dev bridge ready on port %d (this Mac only)' % PORT)
