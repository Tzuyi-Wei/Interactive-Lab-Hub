# Writes every parameter of the particlesGpu component to a file so Claude can read it.
# Run in the Textport (changes nothing):
#   exec(open('/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/td_dump_particle_pars.py').read())
import json

OUT = '/Users/weiziyi/Documents/InteractiveLab/Interactive-Lab-Hub/Final Project/code/particle_pars.json'
engine = op('/project1/music/particles/particlesGpu')
rows = []
for p in engine.customPars:
    row = {'page': p.page.name, 'name': p.name, 'label': p.label, 'style': p.style,
           'value': str(p.eval()), 'default': str(p.default), 'expr': p.expr or ''}
    if p.isMenu:
        row['menu'] = list(p.menuNames)
        row['menu_labels'] = list(p.menuLabels)
    rows.append(row)
inside = [(c.name, c.OPType) for c in engine.children]
with open(OUT, 'w') as f:
    json.dump({'pars': rows, 'children': inside}, f, indent=1)
print('wrote', len(rows), 'parameters to', OUT)
