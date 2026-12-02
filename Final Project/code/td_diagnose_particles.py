# Prints where the particle image gets lost on its way to /project1/emotion/display.
# Run in the Textport (changes nothing):
#   exec(open('/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/td_diagnose_particles.py').read())


def brightness(top):
    try:
        import numpy
        a = top.numpyArray()
        return 'avg %.3f max %.3f' % (float(a[..., :3].mean()), float(a[..., :3].max()))
    except Exception as e:
        return 'cannot read (%s)' % e


wrap = op('/project1/music/particles')
engine = op('/project1/music/particles/particlesGpu')
screen = op('/project1/music/screen')
print('--- engine', engine.path if engine else 'MISSING', engine.OPType if engine else '')
if engine:
    pars = {p.name: p for p in engine.customPars}
    print('  custom pars:', len(pars))
    for name in ('Create', 'Birth', 'Life', 'Turbmag', 'Play', 'Active', 'Reset', 'Resolution', 'Resolutionw'):
        if name in pars:
            print('   %-12s %s %s' % (name, pars[name].eval(), ('expr: ' + pars[name].expr) if pars[name].expr else ''))
    print('  pages:', [pg.name for pg in engine.customPages])
    print('  out TOPs depth 1:', [o.path for o in engine.findChildren(type=outTOP, depth=1)])
    print('  any out TOPs:', [o.path for o in engine.findChildren(type=outTOP)][:10])
    print('  TOP outputs of the component:', [str(c) for c in engine.outputConnectors][:5])
    print('  errors:', engine.errors(recurse=True)[:400] or 'none')
print('--- wrapper out TOPs:', [o.path for o in wrap.findChildren(type=outTOP, depth=1)] if wrap else 'no wrapper')
print('--- screen', screen.path if screen else 'MISSING')
if screen:
    print('  top par:', repr(screen.par.top.eval()), ' size', screen.width, 'x', screen.height, ' ', brightness(screen))
    print('  errors:', screen.errors() or 'none', ' warnings:', screen.warnings() or 'none')
d = op('/project1/emotion/display_mix')
if d:
    print('--- display_mix inputs:', [i.path for i in d.inputs])
    for i in d.inputs:
        print('   %-40s %dx%d %s' % (i.path, i.width, i.height, brightness(i)))
