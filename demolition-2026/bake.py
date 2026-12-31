# Bakes the film once: blender --background --factory-startup --python bake.py -- [fall] [rubble] [dust]
# no argument = everything. Results go to cache/ and scene.py only reads them.
import bpy, sys, os, time, math, random
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
STAGES = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
STAGES = STAGES or ['fall', 'rubble', 'dust']
FEND = 262
os.makedirs(CACHE, exist_ok=True)
def die(m): print('BAKE FAILED:', m, flush=True); os._exit(1)

def empty(end, sub=12, it=30, g=-11):
    s = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    s.render.fps = FPS; s.frame_start = 1; s.frame_end = end
    if s.rigidbody_world: bpy.ops.rigidbody.world_remove()
    bpy.ops.rigidbody.world_add(); w = s.rigidbody_world; w.substeps_per_frame = sub; w.solver_iterations = it
    w.point_cache.frame_start = 1; w.point_cache.frame_end = end
    col = bpy.data.collections.new('rb'); s.collection.children.link(col); w.collection = col
    cc = bpy.data.collections.new('con'); s.collection.children.link(cc); w.constraints = cc; s.gravity = (0, 0, g)
    return s, col, cc

# ------------------------------------------------------------------ the collapse
def fall():
    TH, WK, DL, RD, RC, TU, KICK = 15., .2, .4, .25, .4, float(os.environ.get('TU', 8500)), 1.7
    s, col, cc = empty(FEND-T0+1); tm = time.time()
    bpy.ops.mesh.primitive_plane_add(size=600); p = bpy.context.object; p.location.z = -88; col.objects.link(p)
    p.rigid_body.type = 'PASSIVE'; p.rigid_body.friction = .9
    bpy.ops.mesh.primitive_cube_add(size=1, location=(23-X[3], 0, 0)); q = bpy.context.object; q.scale = (36.6, 12.6, 180); col.objects.link(q)
    q.rigid_body.type = 'PASSIVE'; q.rigid_body.collision_shape = 'BOX'      # the third tower is solid
    bpy.ops.object.effector_add(type='TURBULENCE', location=(0, 0, 45)); fo = bpy.context.object
    fo.field.strength = TU; fo.field.size = 9; fo.field.noise = 1; fo.field.flow = 0; fo.field.seed = 3
    bpy.ops.mesh.primitive_cube_add(size=C*.985); b = bpy.context.object; me = b.data; bpy.data.objects.remove(b)
    rnd = random.Random(7); B = {}; FD = [rnd.random() for _ in range(12)]
    FK = {(i, j): [rnd.gauss(0, 1) for _ in range(5)] for i in range(4) for j in range(15)}
    for c in range(COLS):
        for r in range(ROWS):
            if not on('6', c, r): continue
            for d in range(DEP):
                o = bpy.data.objects.new(f'b{c}_{r}_{d}', me); col.objects.link(o); B[c, r, d] = o
                o.location = ((c-(COLS-1)/2)*C, (d-(DEP-1)/2)*C, (r+.5)*C); rb = o.rigid_body
                rb.mass = 50; rb.friction = .7; rb.restitution = .02; rb.collision_shape = 'BOX'; rb.use_margin = True; rb.collision_margin = .02
                rb.linear_damping = min(.9, .04+DL*max(0, 1-r/14)+RD*FD[r//3]+RC*rnd.random()**2); rb.angular_damping = .12
    rel = {}
    for (c, r, d), o in B.items():     # released with the charges: left to right, then the waist, then the top
        t = .30*c/(COLS-1)+(0 if r < 13 else .30 if r < 19 else .50)+rnd.uniform(0, .05)
        fr = 2+round(t*FPS); rel[c, r, d] = fr; rb = o.rigid_body
        rb.kinematic = True; rb.keyframe_insert('kinematic', frame=1); rb.kinematic = False; rb.keyframe_insert('kinematic', frame=fr)
        if fr > 2:                     # the blast shock turns and shoves each piece a little as it lets go
            k = FK[(c//3, r//2)]; l0 = o.location.copy()
            o.keyframe_insert('location', frame=fr-1); o.keyframe_insert('rotation_euler', frame=fr-1)
            o.rotation_euler = [math.radians(KICK*(.7*k[i]+.6*rnd.gauss(0, 1))) for i in range(3)]
            o.location = l0+Vector((k[3]*.045+rnd.gauss(0, .02), k[4]*.035+rnd.gauss(0, .02)-(.03 if d == 0 else 0), 0))
            o.keyframe_insert('location', frame=fr); o.keyframe_insert('rotation_euler', frame=fr); o.location = l0; o.rotation_euler = (0, 0, 0)
    weak = {1, 3, 5, 7, 10, 13, 16, 18, 20, 22, 24, 26, 27}; n = 0; pairs = []; keys = list(B); ix = {k: i for i, k in enumerate(keys)}
    for (c, r, d), o in B.items():
        for ax, (dc, dr, dd) in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1))):
            k2 = (c+dc, r+dr, d+dd); q = B.get(k2)
            if not q: continue
            e = bpy.data.objects.new(f'k{n}', None); e.location = (o.location+q.location)/2; cc.objects.link(e); n += 1
            k = e.rigid_body_constraint; k.type = 'FIXED'; k.object1 = o; k.object2 = q; k.use_breaking = True; k.disable_collisions = False
            th = TH*rnd.uniform(.5, 1.5)
            if ax == 1 and r in weak: th *= WK
            elif ax != 1 and rnd.random() < .25: th *= WK*1.5
            k.breaking_threshold = th; pairs.append((ix[c, r, d], ix[k2]))
    P = []
    for f in range(1, s.frame_end+1):
        s.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
        P.append([[v for row in B[k].evaluated_get(dg).matrix_world for v in row] for k in keys])
    P = np.array(P, np.float32).reshape(len(P), len(keys), 4, 4); P[:, :, 0, 3] += X[3]
    # before a chunk is released it must stand exactly still
    for i, k in enumerate(keys):
        P[:max(1, rel[k]-2), i] = P[0, i]
    L = P[:, :, :3, 3]; vis = (L[..., 2] > -1.5)
    fr = min(SWAP-T0, len(P)-1); minx = np.where(vis, L[..., 0], 999)[:fr+1].min()
    print(f'fall: {len(keys)} chunks, {n} joints, {time.time()-tm:.0f}s, leftmost visible chunk X={minx:.1f}')
    for f in (24, 50, 72, 93): print(f'  t+{f/24:.1f}s top {L[f, :, 2].max():.0f} m')
    if minx-2.6 < 41: die('a chunk reaches the third tower')
    debris(P, np.array(keys), np.array(pairs), rel)

def debris(P, keys, pairs, rel):
    """fragments, plates and glass thrown out where the joints break"""
    R = np.random.default_rng(11); nf = len(P); A, B_ = pairs[:, 0], pairs[:, 1]
    Q = P[:, :, :3, 3]; d0 = Q[0, B_]-Q[0, A]
    now = np.einsum('fnij,nj->fni', P[:, A][:, :, :3, :3], d0)+Q[:, A]
    gap = np.linalg.norm(now-Q[:, B_], axis=2) > .22
    brk = np.where(gap.any(0), gap.argmax(0), 9999)
    pos, vel, t0, size, kind = [], [], [], [], []
    def add(p, v, t, s, k): pos.append(p); vel.append(v); t0.append(t); size.append(s); kind.append(k)
    V = np.zeros_like(P[..., :3, 3]); V[1:] = (P[1:, :, :3, 3]-P[:-1, :, :3, 3])*FPS
    for i in np.where(brk < SWAP-T0-4)[0]:
        f = brk[i]; a, b = A[i], B_[i]; m = (P[f, a, :3, 3]+P[f, b, :3, 3])/2; v = (V[f, a]+V[f, b])/2
        if m[2] < 2: continue
        for _ in range(R.integers(4, 8)):
            s = min(1.3, .17*(1/(1-R.random()*.985))**.62)
            add(m+R.uniform(-1.4, 1.4, 3), v+R.normal(0, 1, 3)*np.array([2.6, 3.2, 2.2])/(.6+s), f, s, 0)
        side = np.sign(m[0]-X[3]); edge = abs(m[0]-X[3]) > 14.5       # pieces of the outer walls peel off into the open air
        for _ in range(R.integers(2, 6) if m[1] < -2 or edge else 0):
            s = min(1.5, .24*(1/(1-R.random()*.98))**.6); front = m[1] < -2 and (R.random() < .6 or not edge); q = m.copy()
            if front: q[1] = -6.5
            else: q[0] = X[3]+side*18.5
            w = np.array([R.normal(0, 2.4), -abs(R.normal(1.5, 3.2)), R.normal(.5, 2.4)]) if front else np.array([side*abs(R.normal(1.2, 2.9)), R.normal(0, 2.5), R.normal(.8, 2.4)])
            add(q+R.uniform(-1.4, 1.4, 3)*[1, .2, 1], v*.55+w, f+R.uniform(0, 14), s, 0)
        if R.random() < .20: add(m*[1, 0, 1]+[0, -6.6, 0]+R.uniform(-1, 1, 3)*[1, .1, 1], v*.7+[R.normal(0, 1.6), -abs(R.normal(1, 1.6)), R.normal(0, 1)], f+R.uniform(0, 8), R.uniform(1.0, 2.2), 1)
    for (c, r, d), fr in rel.items():     # window glass
        if d not in (0,) : continue
        p = np.array([X[3]+(c-(COLS-1)/2)*C, -6.1, (r+.5)*C])
        near = min((abs(p[2]-q[3])+abs(p[0]-q[1])*.6, q[0]) for q in charges())
        t = (near[1]-5.0)*FPS+1 if near[0] < 7 else fr+R.uniform(0, 5); out = 13 if near[0] < 7 else 3
        for _ in range(16 if near[0] < 7 else 9):
            add(p+R.uniform(-.8, .8, 3)*[1, .1, 1], np.array([R.normal(0, 2.2), -abs(R.normal(0, out*.6))-1, R.normal(0, 2.5)]), t, R.uniform(.10, .34), 2)
    pos, vel, t0, size, kind = np.array(pos), np.array(vel), np.array(t0, float), np.array(size), np.array(kind)
    T = np.full((nf, len(pos), 3), -50., np.float32); k = np.where(kind == 2, .05, np.where(kind == 1, .012, .02/np.sqrt(size/.3)))
    p, v, sub = pos.copy(), vel.copy(), 4; h = 1/FPS/sub
    for f in range(nf):
        for q in range(sub):
            live = (f+q/sub >= t0) & (p[:, 2] > -.5); a = -k[:, None]*np.linalg.norm(v, axis=1)[:, None]*v; a[:, 2] -= 9.8
            v[live] += a[live]*h; p[live] += v[live]*h
        w = (f >= t0) & (p[:, 2] > -.4); T[f, w] = p[w]
    seen = T[..., 2] > 0; lx = np.where(seen, T[..., 0], 999).min()
    print(f'debris: {len(pos)} pieces, leftmost X={lx:.1f}')
    if lx < 41.3:                         # keep it away from the third tower: slow the few that go far
        bad = np.where(seen, T[..., 0], 999).min(0) < 41.6; T[:, bad] = -50; print('  removed', int(bad.sum()), 'strays')
    ax = R.normal(0, 1, (len(pos), 3)); ax /= np.linalg.norm(ax, axis=1)[:, None]
    np.savez_compressed(os.environ.get('FALL_OUT', CACHE+'/fall.npz'), P=P, keys=keys, T=T, size=size, kind=kind, axis=ax, spin=R.uniform(2, 11, len(pos))/(.5+size), t0=t0)

# ------------------------------------------------------------------ the heap that is left
def rubble():
    N = 520; s, col, cc = empty(90, 10, 20, -9.8); rnd = random.Random(21); tm = time.time()
    xs, ys = np.arange(36, 104, .5), np.arange(-34, 16, .5); gx, gy = np.meshgrid(xs, ys); gz = np.maximum(mound(gx, gy), 0)
    V = np.stack([gx, gy, gz], -1).reshape(-1, 3); w = len(xs); F = [(j*w+i, j*w+i+1, (j+1)*w+i+1, (j+1)*w+i) for j in range(len(ys)-1) for i in range(w-1)]
    me = bpy.data.meshes.new('mound'); me.from_pydata(V.tolist(), [], F); o = bpy.data.objects.new('mound', me); col.objects.link(o)
    o.rigid_body.type = 'PASSIVE'; o.rigid_body.collision_shape = 'MESH'; o.rigid_body.friction = 1
    for cx, sx in ((82.5, 9.0), (23, 36)):   # the column of the 7 and the third tower
        bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, 0, 20)); q = bpy.context.object; q.scale = (sx, 12, 40); col.objects.link(q)
        q.rigid_body.type = 'PASSIVE'; q.rigid_body.collision_shape = 'BOX'
    O, spec = [], []
    for i in range(N):
        big = rnd.random() < .45; wd, dp, t = (rnd.uniform(1.5, 3.3), rnd.uniform(1.1, 2.6), rnd.uniform(.22, .34)) if big else (rnd.uniform(.5, 1.5), rnd.uniform(.4, 1.2), rnd.uniform(.2, .55))
        sd = 1000+i; v, f = plate(random.Random(sd), wd, dp, t); m = bpy.data.meshes.new('p'); m.from_pydata(v, [], f)
        o = bpy.data.objects.new(f'p{i}', m); col.objects.link(o); rb = o.rigid_body; rb.mass = wd*dp*t*20; rb.collision_shape = 'CONVEX_HULL'
        rb.friction = .95; rb.restitution = 0; rb.linear_damping = .15; rb.angular_damping = .5; rb.use_margin = True; rb.collision_margin = .01
        for _ in range(99):
            x, y = rnd.gauss(67, 10.5), rnd.gauss(-9, 5.5)
            if 45 < x < 97 and -24 < y < 8 and not (76 < x < 89 and y > -8.4) and rnd.random() < .25+mound(x, y)/2.6: break
        o.location = (x, y, mound(x, y)+.8+(i % 9)*.75); o.rotation_euler = (rnd.gauss(0, .5), rnd.gauss(0, .5), rnd.uniform(0, 6.3))
        O.append(o); spec.append((sd, wd, dp, t))
    for f in range(1, 91): s.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); M = np.array([[list(r) for r in o.evaluated_get(dg).matrix_world] for o in O], np.float32)
    z = M[:, 2, 3]; ok = (z > -.5) & (z < 6.5)
    print(f'rubble: {ok.sum()} pieces settled, highest {z[ok].max():.1f} m, {time.time()-tm:.0f}s')
    if ok.sum() < N*.8: die('rubble did not settle')
    np.savez_compressed(CACHE+'/rubble.npz', M=M[ok], spec=np.array(spec)[ok])

if __name__ == '__main__':
    if 'fall' in STAGES: fall()
    if 'rubble' in STAGES: rubble()
    if 'dust' in STAGES:
        import dust; dust.run()
    print('BAKE OK', STAGES, flush=True); os._exit(0)
