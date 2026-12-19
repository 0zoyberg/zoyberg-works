"""The rig: a 29-bone armature, skin weights computed in numpy, and a keyframed four-leg walk.
Every pose is first computed in world space (one rigid matrix D per bone, rest -> posed) with
analytic two-bone IK for the legs, then converted to Blender's bone-local channels."""
import bpy, numpy as np
from math import sin, cos, pi, radians
from mathutils import Matrix
import anatomy

F32 = np.float32
SIDES = (('L', 1.0), ('R', -1.0))
Yv = np.array([0.0, 1.0, 0.0])


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bone_table(J):
    """name, head, tail, parent, influence radius"""
    hinge = anatomy.skull_pt(anatomy.JAW_HINGE[0], 0, anatomy.JAW_HINGE[1])
    T = [('root', (0, 0.2, 0.92), (0, 0.2, 1.02), None, 0.0),
         ('hips', (0, 0.525, 0.905), (0, 0.645, 0.868), 'root', 0.19),
         ('lumbar', (0, 0.525, 0.905), (0, 0.205, 0.927), 'hips', 0.20),
         ('chest', (0, 0.205, 0.927), (0, -0.205, 0.922), 'lumbar', 0.24),
         ('neck1', (0, -0.205, 0.922), (0, -0.36, 0.975), 'chest', 0.17),
         ('neck2', (0, -0.36, 0.975), (0, -0.497, 1.03), 'neck1', 0.14),
         ('head', (0, -0.50, 1.035), (0, -0.70, 0.99), 'neck2', 0.13),
         ('jaw', tuple(hinge), (0, -0.78, 0.83), 'head', 0.0),
         ('tail1', (0, 0.645, 0.868), (0, 0.815, 0.785), 'hips', 0.06),
         ('tail2', (0, 0.815, 0.785), (0, 0.905, 0.668), 'tail1', 0.05),
         ('tail3', (0, 0.905, 0.668), (0, 0.975, 0.64), 'tail2', 0.045)]
    for sd, sx in SIDES:
        j = J[sd]
        T += [(f'scapula.{sd}', j['scap'], j['shoulder'], 'chest', 0.085),
              (f'upperarm.{sd}', j['shoulder'], j['elbow'], f'scapula.{sd}', 0.10),
              (f'forearm.{sd}', j['elbow'], j['wrist'], f'upperarm.{sd}', 0.065),
              (f'hand.{sd}', j['wrist'], j['mcp'], f'forearm.{sd}', 0.05),
              (f'toes_f.{sd}', j['mcp'], j['ftip'], f'hand.{sd}', 0.045),
              (f'thigh.{sd}', j['hip'], j['knee'], 'hips', 0.12),
              (f'shin.{sd}', j['knee'], j['hock'], f'thigh.{sd}', 0.07),
              (f'foot.{sd}', j['hock'], j['mtp'], f'shin.{sd}', 0.045),
              (f'toes_h.{sd}', j['mtp'], j['htip'], f'foot.{sd}', 0.045)]
    return [(n, np.array(h, float), np.array(t, float), p, r) for (n, h, t, p, r) in T]


def make_armature(J, coll):
    T = bone_table(J)
    arm = bpy.data.armatures.new('SmilodonRig'); ob = bpy.data.objects.new('SmilodonRig', arm); coll.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    for name, h, t, par, r in T:
        b = arm.edit_bones.new(name); b.head = h; b.tail = t; b.roll = 0.0
        if par: b.parent = eb[par]; b.use_connect = False
        eb[name] = b
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ob.pose.bones: pb.rotation_mode = 'QUATERNION'
    rest = {b.name: np.array(b.matrix_local) for b in arm.bones}
    ob.hide_render = True
    return ob, T, rest


# ------------------------------------------------------------------ skin weights
def seg_dist(P, a, b):
    ab = (b - a).astype(F32); t = np.clip(((P - a.astype(F32)) @ ab) / float(ab @ ab), 0, 1)
    return np.linalg.norm(P - a.astype(F32) - t[:, None] * ab, axis=1)


def skin_weights(P, T, jawmask, lap, smooth=6):
    n = len(P); names = [t[0] for t in T]; W = np.zeros((n, len(T)), F32)
    for i, (name, h, t, par, r) in enumerate(T):
        if r <= 0: continue
        d = seg_dist(P, h, t)
        w = (r / np.maximum(d, 0.25 * r)) ** 6
        if name[-2:] in ('.L', '.R'):
            w = w * sstep(-0.015, 0.03, P[:, 0] * (1 if name.endswith('.L') else -1))
        W[:, i] = w
    W /= W.sum(1, keepdims=True)
    ih = names.index('head'); hm = sstep(-0.47, -0.54, P[:, 1])       # everything in front of the atlas is head
    W *= (1 - hm)[:, None]; W[:, ih] += hm
    for _ in range(smooth): W = 0.5 * W + 0.5 * lap.avg(W)
    ij = names.index('jaw'); jm = np.clip(jawmask, 0, 1)
    W *= (1 - jm)[:, None]; W[:, ij] = jm
    W[W < 0.03] = 0
    W /= W.sum(1, keepdims=True)
    return W, names


def assign_groups(ob, W, names, levels=32):
    for i, nm in enumerate(names):
        vg = ob.vertex_groups.new(name=nm)
        q = np.rint(W[:, i] * levels).astype(np.int32)
        for l in range(1, levels + 1):
            idx = np.nonzero(q == l)[0]
            if len(idx): vg.add(idx.tolist(), l / levels, 'REPLACE')


def bind(body, arm_ob):
    m = body.modifiers.new('Armature', 'ARMATURE'); m.object = arm_ob
    body.parent = arm_ob
    return m


def parent_to_bone(ob, arm_ob, bone):
    """rigid follow; the object's own loc/rot/scale stay in world space at rest"""
    b = arm_ob.data.bones[bone]
    ob.parent = arm_ob; ob.parent_type = 'BONE'; ob.parent_bone = bone
    ob.matrix_parent_inverse = (arm_ob.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()


# ------------------------------------------------------------------ pose maths
def Tm(p):
    M = np.eye(4); M[:3, 3] = p; return M


def R4(R):
    M = np.eye(4); M[:3, :3] = R; return M


def about(p, R):
    p = np.asarray(p, float)
    return Tm(p) @ R4(R) @ Tm(-p)


def Rx(a): c, s = cos(a), sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def Ry(a): c, s = cos(a), sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def Rz(a): c, s = cos(a), sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def nrm(v): return v / np.linalg.norm(v)


def frame(d):
    y = nrm(d); z = nrm(np.cross([1.0, 0, 0], y)); x = np.cross(y, z)
    return np.stack([x, y, z], 1)


def seg_xform(a0, b0, a1, b1):
    """rigid matrix taking the rest segment a0->b0 onto a1->b1 (no twist about the world X reference)"""
    R = frame(b1 - a1) @ frame(b0 - a0).T
    return Tm(a1) @ R4(R) @ Tm(-np.asarray(a0, float))


def ik(a, c, l1, l2, pole):
    d = c - a; L = np.linalg.norm(d); u = d / L
    L = min(max(L, abs(l1 - l2) * 1.02), (l1 + l2) * 0.998)
    ca = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L); sa = np.sqrt(max(1 - ca * ca, 0))
    p = pole - (pole @ u) * u; p = nrm(p)
    mid = a + u * (l1 * ca) + p * (l1 * sa)
    return mid, mid + nrm(a + u * L - mid) * l2


def lerp(a, b, t): return a + (b - a) * t


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Walk:
    """lateral-sequence walk in place: LH -> LF -> RH -> RF, period 1.2 s"""
    T = 1.2            # seconds per cycle
    S = 0.44           # stance travel of a paw [m]
    BETA = 0.62        # duty factor
    PH0 = 0.49         # phase at the moment the statue starts to move (closest to the sculpted pose)
    OFF = {'hL': 0.0, 'fL': 0.25, 'hR': 0.5, 'fR': 0.75}
    YC_F, YC_H = -0.235, 0.665
    SPEED = S / (BETA * T)          # how fast the ground slides back under the cat [m/s]

    def __init__(s, J, T):
        s.J = J; s.h = {n: h for (n, h, t, p, r) in T}; s.names = [t[0] for t in T]; s.par = {t[0]: t[3] for t in T}
        s.hinge = s.h['jaw']

    @staticmethod
    def cycle(phi, fore):
        """-> y in stride units (-0.5 front .. 0.5 back), lift, lean of the metapodial [deg], swing 0..1"""
        b = Walk.BETA
        td, mid, off, sw = (30, 20, -6, 30) if fore else (22, 10, -22, 22)
        if phi < b:
            u = phi / b; y = -0.5 + u; z = 0.0
            th = lerp(td, mid, smooth(0, 0.3, u)); th = lerp(th, off, smooth(0.55, 1, u)); v = 0.0; k = 0.0
        else:
            v = (phi - b) / (1 - b); m = (1 - b) / b
            h00 = 2 * v ** 3 - 3 * v ** 2 + 1; h10 = v ** 3 - 2 * v ** 2 + v; h01 = -2 * v ** 3 + 3 * v ** 2; h11 = v ** 3 - v ** 2
            y = h00 * 0.5 + h10 * m - h01 * 0.5 + h11 * m
            k = sin(pi * v); z = (0.095 if fore else 0.075) * k ** 1.5
            th = lerp(off, td, smooth(0.3, 1, v)) - sw * k
        return y, z, th, k

    def leg(s, D, sd, sx, ph, w, fore):
        j = s.J[sd]
        phi = (ph + s.OFF[('f' if fore else 'h') + sd]) % 1.0
        y, z, th, k = s.cycle(phi, fore)
        if fore: root, mid0, end0, ball0, tip0 = j['shoulder'], j['elbow'], j['wrist'], j['mcp'], j['ftip']
        else: root, mid0, end0, ball0, tip0 = j['hip'], j['knee'], j['hock'], j['mtp'], j['htip']
        off0 = end0 - ball0; th0 = np.degrees(np.arctan2(off0[1], off0[2]))
        ballw = np.array([ball0[0], (s.YC_F if fore else s.YC_H) + s.S * y, ball0[2] + z])
        ball = lerp(ball0, ballw, w)
        a = w * radians(th0 - th)                               # +a leans the metapodial forward
        end = ball + Rx(a) @ off0
        if fore:
            sig = w * radians(9) * float(np.clip(2 * y, -1, 1))
            D[f'scapula.{sd}'] = D['chest'] @ about(j['scap'], Rx(sig))
            r1 = (D[f'scapula.{sd}'] @ np.r_[root, 1.0])[:3]
        else:
            r1 = (D['hips'] @ np.r_[root, 1.0])[:3]
        l1 = np.linalg.norm(mid0 - root); l2 = np.linalg.norm(end0 - mid0)
        mid, end2 = ik(r1, end, l1, l2, mid0 - root)          # pole = the sculpted bend, so w=0 gives the statue exactly
        ball = ball + (end2 - end)
        n = ('upperarm', 'forearm', 'hand', 'toes_f') if fore else ('thigh', 'shin', 'foot', 'toes_h')
        D[f'{n[0]}.{sd}'] = seg_xform(root, mid0, r1, mid)
        D[f'{n[1]}.{sd}'] = seg_xform(mid0, end0, mid, end2)
        D[f'{n[2]}.{sd}'] = seg_xform(end0, ball0, end2, ball)
        D[f'{n[3]}.{sd}'] = Tm(ball) @ R4(Rx(a * k ** 0.7)) @ Tm(-ball0)       # toes flat in stance, trailing in swing

    def pose(s, tau, w, jaw=0.0, head_yaw=0.0, head_pitch=0.0, flick=0.0):
        """tau: seconds of walking, w: 0 statue .. 1 full walk. -> {bone: 4x4 rest->posed}"""
        ph = tau / s.T + s.PH0; a2 = 2 * pi * ph; h = s.h; D = {}
        D['root'] = Tm((0.005 * sin(a2) * w, 0, (0.007 * cos(2 * a2 + 0.6) - 0.006) * w))
        yaw_h = -radians(2.6) * cos(a2 - 0.6) * w
        yaw_c = -radians(2.0) * cos(a2 + pi / 2 - 0.6) * w
        roll_h = radians(1.6) * sin(a2) * w; roll_c = -radians(1.2) * sin(a2 + pi / 2) * w
        D['hips'] = D['root'] @ about(h['hips'], Rz(yaw_h) @ Ry(roll_h))
        rel = (yaw_c - yaw_h) / 2
        D['lumbar'] = D['hips'] @ about(h['lumbar'], Rz(rel) @ Ry(-roll_h * 0.5))
        D['chest'] = D['lumbar'] @ about(h['chest'], Rz(rel) @ Ry(-roll_h * 0.5 + roll_c))
        nod = radians(1.3) * sin(2 * a2 + 1.0) * w
        sway = radians(1.6) * sin(a2 + 1.2) * w
        hy = head_yaw / 3 - yaw_c / 3 + sway / 3; hp = head_pitch / 3
        D['neck1'] = D['chest'] @ about(h['neck1'], Rz(hy) @ Rx(nod * 0.5 + hp) @ Ry(-roll_c * 0.4))
        D['neck2'] = D['neck1'] @ about(h['neck2'], Rz(hy) @ Rx(-nod * 0.2 + hp) @ Ry(-roll_c * 0.3))
        D['head'] = D['neck2'] @ about(h['head'], Rz(hy) @ Rx(-nod * 0.5 + hp) @ Ry(-roll_c * 0.3))
        D['jaw'] = D['head'] @ about(s.hinge, Rx(jaw))
        tw = radians(5) * sin(a2 + 2.0) * w
        D['tail1'] = D['hips'] @ about(h['tail1'], Rz(tw + flick * 0.5) @ Rx(radians(3) * sin(2 * a2) * w))
        D['tail2'] = D['tail1'] @ about(h['tail2'], Rz(radians(6) * sin(a2 + 1.3) * w + flick * 0.9))
        D['tail3'] = D['tail2'] @ about(h['tail3'], Rz(radians(7) * sin(a2 + 0.6) * w + flick * 1.2))
        for sd, sx in SIDES:
            s.leg(D, sd, sx, ph, w, True); s.leg(D, sd, sx, ph, w, False)
        return D


def apply_pose(arm_ob, rest, par, D, frame_no, prev):
    """world-space bone matrices D -> bone-local loc/quat keys"""
    for pb in arm_ob.pose.bones:
        n = pb.name; M = rest[n]; p = par[n]
        if p is None: L = np.linalg.inv(M) @ D[n] @ M
        else: L = np.linalg.inv(M) @ np.linalg.inv(D[p]) @ D[n] @ M
        q = Matrix(L[:3, :3].tolist()).to_quaternion()
        if n in prev and prev[n].dot(q) < 0: q.negate()
        prev[n] = q.copy()
        pb.location = L[:3, 3].tolist(); pb.rotation_quaternion = q
        pb.keyframe_insert('location', frame=frame_no); pb.keyframe_insert('rotation_quaternion', frame=frame_no)
