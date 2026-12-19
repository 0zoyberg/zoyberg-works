# make_stats.py - writes stats.md from dev/build_log.json.   python3 make_stats.py "<work end, YYYY-MM-DD HH:MM>"
import json, os, sys, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
L = json.load(open(os.path.join(HERE, 'dev', 'build_log.json')))
code = ['build.py', 'render_stills.py', 'render_film.py', 'render_film.sh', 'masks.py', 'refgeo.py', 'make_stats.py'] + \
       sorted('smil/' + f for f in os.listdir(os.path.join(HERE, 'smil')) if f.endswith('.py'))
loc = {f: sum(1 for _ in open(os.path.join(HERE, f))) for f in code}
start = dt.datetime(2026, 12, 17, 17, 39)
end = dt.datetime.strptime(sys.argv[1], '%Y-%m-%d %H:%M') if len(sys.argv) > 1 else dt.datetime.now()
mins = int((end - start).total_seconds() // 60)
acc = L['accuracy']; v = L['accuracy_views_final']
T = lambda k: f"{L.get(k, 0):.1f} s"
rows = [('00 skull', '00_skull', '-'), ('01 bones', '01_bones', T('time_01_bones')), ('02 blobs', '02_blobs', T('time_02_blobs')),
        ('03 forms', '03_forms', T('time_03_forms')), ('04 detail', '04_detail', T('time_04_detail')),
        ('05 fur', '05_fur', T('time_05_fur')), ('06 paint', '06_paint', T('time_06_paint')), ('07 alive', '07_alive', T('time_rig') + ' (rig + walk)')]
out = ['# Smilodon fatalis - stats', '',
       '| | |', '|---|---|',
       f"| Lines of code | {sum(loc.values())} ({', '.join(f'{k} {n}' for k, n in loc.items())}) |",
       f"| Bone objects | {L['bones'] - 2} bones + 2 sabres = {L['bones']} ({L['bone_verts']:,} verts) |",
       f"| Muscle blobs | {L['blobs']} |",
       f"| Sculpt strokes | {L['strokes_total']:,} (detail {L['strokes_detail']:,} + fur {' + '.join(f'{n:,}' for n in L['strokes_fur'])}) |",
       f"| Final clay mesh | {L['vertices']:,} vertices (constant topology, passes 04-06 are shape keys + attributes) |",
       f"| Full build (blender -b -P build.py) | {L['build_seconds']:.0f} s, accuracy renders included ({L['time_accuracy']:.0f} s) |",
       f"| Total wall-clock time of work | {mins // 60} h {mins % 60:02d} min ({start:%H:%M} - {end:%H:%M} EST, final film render excluded) |",
       '', '## Accuracy per pass (silhouette IoU, mean of front / left / back / right)', '',
       '| Pass | Accuracy | Build time |', '|---|---|---|']
out += [f"| {a} | {acc[b] * 100:.1f} % | {t} |" for a, b, t in rows]
out += ['', f"Final views: front {v['front'] * 100:.1f} %, left {v['left'] * 100:.1f} %, back {v['back'] * 100:.1f} %, right {v['right'] * 100:.1f} %.",
        'Skull, bones and blobs score low by design: they are only the inner structure, compared against the full-body masks.', '',
        '## Notes', '',
        '- Scale: withers = 1.00 m. With the reference proportions this gives nose to tail tip 1.63 m (nose to tail base about 1.5 m; '
        'literature gives about 1.75 m for a 1 m tall S. fatalis, the reference cat is a little compact).',
        '- Forms: an SDF sweep (super-elliptic sections) + generalized-cylinder legs fitted to the side / front masks, then trimmed by '
        'soft (blurred) silhouette templates; voxel remesh at 2.1 mm.',
        '- Accuracy is measured from real EEVEE orthographic silhouette renders (private scene), crop to bbox, scale to the same width, '
        'centre alignment, IoU; overlays in accuracy_*.png (red = reference only, blue = model only).',
        '- Everything is procedural: no downloaded assets, models, textures or image-to-3D.']
open(os.path.join(HERE, 'stats.md'), 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
