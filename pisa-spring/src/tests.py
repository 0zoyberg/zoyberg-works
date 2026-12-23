"""Angle, loop and clearance tests on the evaluated scene.  Blender -b anim.blend -P src/tests.py"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import motion
from motion import tof, lean
from dims import *
sc = bpy.context.scene
O = bpy.data.objects


def ev(n):
    return O[n].evaluated_get(bpy.context.evaluated_depsgraph_get())


def verts(n):
    o = ev(n); me = o.data
    c = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', c)
    M = np.array(o.matrix_world); return c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


ok = True
print('T ANGLE TEST (axis of the evaluated mesh, base centre to top centre; allowed 0.05)')
for f in (1, 92, 135, 146, 360):
    sc.frame_set(f); p = verts('axis_probe')
    a, b = math.degrees(math.atan2(p[1, 0] - p[0, 0], p[1, 2] - p[0, 2])), lean(tof(f))
    ok &= abs(a - b) < .05
    print(f'T  frame {f:3d}  lean(t) {b:7.3f}  measured {a:7.3f}  diff {a - b:+.4f}  {"ok" if abs(a - b) < .05 else "FAIL"}')


def snap():
    p = verts('axis_probe'); s = {}
    s['ring'], s['hook'], s['boom tip'] = p[2], np.array(ev('hook').matrix_world.translation), np.array(ev('boom_tip').matrix_world.translation)
    return s, {o.name: np.array(o.evaluated_get(dg).matrix_world) for dg in [bpy.context.evaluated_depsgraph_get()] for o in sc.objects
               if not o.hide_render or o.type == 'EMPTY'}, \
        {f'{k}:{b.name}': b.value for k in ('flag', 'cable') for b in ev(k).data.shape_keys.key_blocks} if ev('flag').data.shape_keys else {}, \
        {o.name for o in sc.objects if o.name.startswith(('puff', 'bird_', 'wing_')) and not o.hide_render}


sc.frame_set(1); A = snap(); fa = verts('flag'); ca = verts('cable'); ta = verts('tower')
sc.frame_set(361); B = snap(); fb = verts('flag'); cb = verts('cable'); tb = verts('tower')
print('T LOOP TEST (frame 361 against frame 1; allowed 0.02 m)')
for k in A[0]:
    d = float(np.linalg.norm(A[0][k] - B[0][k])); ok &= d < .02
    print(f'T  {k:9s} {d * 100:.4f} cm  {"ok" if d < .02 else "FAIL"}')
for n, a, b in (('tower mesh', ta, tb), ('flag mesh', fa, fb), ('cable mesh', ca, cb)):
    d = float(np.linalg.norm(a - b, axis=1).max()); ok &= d < .02
    print(f'T  {n:10s} largest vertex difference {d * 100:.4f} cm')
bad = [(n, float(abs(A[1][n] - B[1][n]).max())) for n in A[1] if n in B[1] and not n.startswith(('bird', 'wing', 'puff')) and abs(A[1][n] - B[1][n]).max() > .002]
ok &= not bad and not A[3] and not B[3]
print('T  other objects that differ:', bad or 'none', '| dust or birds visible in 1 / 361:', len(A[3]), '/', len(B[3]))
sc.frame_set(216 + 1); n = [o.name for o in sc.objects if o.name.startswith('puff') and not o.hide_render]
print('T  puffs still visible at 9.0 s:', len(n)); ok &= not n

print('T CLEARANCE (hook + cable against tower and crane, every 2nd frame after the slip)')
lo, hi = (9e9, 0), (9e9, 0)
boom, jib = None, None
for f in range(137, 351, 2):
    sc.frame_set(f); sl = motion.bone_slopes(tof(f))
    H, C = verts('hook'), verts('cable'); P = np.vstack([H, C])
    ax = motion.deform(np.stack([np.zeros(281), np.zeros(281), np.linspace(-2, 60, 281)], -1), sl)
    d = np.linalg.norm(P[:, None] - ax[None], axis=2); j = d.argmin(1)
    z = np.linspace(-2, 60, 281)[j]
    R = np.where(z > 49, 6.3, np.where(z > 45.8, 8.35, 8.55))
    g = float((d.min(1) - R).min())
    if g < lo[0]: lo = (g, f)
    K = np.vstack([verts('crane_boom'), verts('crane_jib')])
    tip = np.array(ev('boom_tip').matrix_world.translation)
    K = K[np.linalg.norm(K - tip, axis=1) > 2.0]
    Q = np.vstack([H[::3], C[np.linalg.norm(C - tip, axis=1) > 2.0]])
    g = min(float(np.linalg.norm(Q[i:i + 200, None] - K[None], axis=2).min()) for i in range(0, len(Q), 200))
    if g < hi[0]: hi = (g, f)
print(f'T  closest to the tower wall: {lo[0]:.2f} m (frame {lo[1]}); closest to boom or jib away from the tip: {hi[0]:.2f} m (frame {hi[1]})')
ok &= lo[0] > 0 and hi[0] > .15
print('T RESULT', 'ALL PASS' if ok else 'SOMETHING FAILED')
