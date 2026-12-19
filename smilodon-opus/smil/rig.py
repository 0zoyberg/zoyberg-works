# rig.py - armature in the standing pose, distance-based skin weights, IK walk cycle
import numpy as np
import bpy
from mathutils import Vector, Matrix
from . import timeline as TL

DEFORM = []


def build_armature(sk, name='SMILODON_RIG'):
    L = sk.L
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones

    def bone(n, h, t, parent=None, deform=True, connect=False, roll=0.0):
        b = eb.new(n); b.head = Vector(h); b.tail = Vector(t); b.roll = roll
        b.use_deform = deform
        if parent:
            b.parent = eb[parent]; b.use_connect = connect
        if deform:
            DEFORM.append(n)
        return b

    sp = lambda yy: Vector((0, yy, float(np.interp(yy, sk.spine[:, 1], sk.spine[:, 2]))))
    DEFORM.clear()
    bone('root', (0, 0.05, 0.0), (0, 0.05, 0.25), deform=False)
    bone('hips', sp(0.70), sp(0.50), 'root')
    bone('lumbar', sp(0.50), sp(0.22), 'hips')
    bone('chest', sp(0.22), sp(-0.22), 'lumbar', connect=True)
    cond = Vector(L['condyle'])
    bone('neck', sp(-0.22), cond + Vector((0, 0.01, -0.01)), 'chest', connect=True)
    bone('head', cond + Vector((0, 0.01, -0.01)), Vector((0, -0.74, 0.88)), 'neck', connect=True)
    hinge = Vector(L['hinge'])
    bone('jaw', hinge, Vector((0, -0.73, 0.765)), 'head')
    t0 = sp(0.69)
    bone('tail1', t0, Vector((0, 0.765, 0.752)), 'hips')
    bone('tail2', Vector((0, 0.765, 0.752)), Vector((0, 0.815, 0.67)), 'tail1', connect=True)
    bone('tail3', Vector((0, 0.815, 0.67)), Vector((0, 0.853, 0.60)), 'tail2', connect=True)
    for S in ('L', 'R'):
        f = L['F' + S]; h = L['H' + S]
        bone(f'scap_{S}', f['scap_top'], f['shoulder'], 'chest', deform=False)
        bone(f'upperarm_{S}', f['shoulder'], f['elbow'], f'scap_{S}', connect=True)
        bone(f'forearm_{S}', f['elbow'], f['wrist'], f'upperarm_{S}', connect=True)
        bone(f'ik_hand_{S}', f['wrist'], f['wrist'] + np.array([0, -0.06, -0.03]), 'root', deform=False)
        bone(f'hand_{S}', f['wrist'], f['toe'], f'ik_hand_{S}')
        bone(f'pole_F_{S}', f['elbow'] + np.array([0, 0.45, 0.0]), f['elbow'] + np.array([0, 0.50, 0.0]), 'root', deform=False)
        bone(f'thigh_{S}', h['hip'], h['knee'], 'hips')
        bone(f'shin_{S}', h['knee'], h['hock'], f'thigh_{S}', connect=True)
        bone(f'ik_foot_{S}', h['hock'], h['toe'], 'root', deform=False)
        bone(f'foot_{S}', h['hock'], h['toe'], f'ik_foot_{S}')
        bone(f'pole_H_{S}', h['knee'] + np.array([0, -0.45, 0.0]), h['knee'] + np.array([0, -0.50, 0.0]), 'root', deform=False)
    bpy.ops.object.mode_set(mode='POSE')
    for S in ('L', 'R'):
        for chain, tgt, pole, pa in ((f'forearm_{S}', f'ik_hand_{S}', f'pole_F_{S}', 0.0), (f'shin_{S}', f'ik_foot_{S}', f'pole_H_{S}', 0.0)):
            c = ob.pose.bones[chain].constraints.new('IK')
            c.target = ob; c.subtarget = tgt; c.pole_target = ob; c.pole_subtarget = pole
            c.chain_count = 2; c.use_tail = True
            c.pole_angle = _pole_angle(ob, chain, pole)
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def _pole_angle(ob, chain, pole):
    """pole angle that keeps the rest pose (standard formula)"""
    arm = ob.data
    b = arm.bones[chain]; base = arm.bones[chain].parent
    pole_loc = arm.bones[pole].head_local
    v1 = b.tail_local - base.head_local
    v2 = pole_loc - base.head_local
    proj = v2 - v2.project(v1)
    x_axis = base.matrix_local.to_3x3() @ Vector((1, 0, 0))
    ang = x_axis.angle(proj)
    if v1.cross(x_axis).dot(proj) < 0:
        ang = -ang
    return -ang


def seg_dist(P, a, b):
    ab = b - a; L2 = ab @ ab + 1e-12
    t = np.clip(((P - a) @ ab) / L2, 0, 1)
    q = a + t[:, None] * ab
    return np.linalg.norm(P - q, axis=1)


def skin_weights(body, rig, sk):
    me = body.data
    P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
    names = [n for n in DEFORM]
    D = np.zeros((len(P), len(names)))
    for j, n in enumerate(names):
        b = rig.data.bones[n]
        D[:, j] = seg_dist(P, np.array(b.head_local), np.array(b.tail_local))
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    for j, n in enumerate(names):
        if n.endswith('_L'):
            D[x < 0.015, j] = 9
        if n.endswith('_R'):
            D[x > -0.015, j] = 9
        if n.startswith(('upperarm', 'forearm', 'hand', 'thigh', 'shin', 'foot')):
            # limbs do not pull the back or the belly line
            D[z > 0.70, j] = 9
        if n == 'jaw':
            mouth_z = np.interp(y, [-0.80, -0.70, -0.62, -0.55], [0.80, 0.783, 0.772, 0.74])
            D[~((y < -0.56) & (z < mouth_z)), j] = 9
            D[(y < -0.56) & (z < mouth_z), j] *= 0.2
        if n.startswith('tail'):
            D[y < 0.70, j] = 9
    W = 1.0 / (D ** 4 + 1e-9)
    # keep the 3 strongest
    idx = np.argsort(-W, axis=1)[:, :3]
    Wk = np.take_along_axis(W, idx, 1)
    Wk /= Wk.sum(1, keepdims=True)
    for vg in list(body.vertex_groups):
        body.vertex_groups.remove(vg)
    vgs = {n: body.vertex_groups.new(name=n) for n in names}
    q = np.round(Wk * 40) / 40.0
    for r in range(3):
        for j, n in enumerate(names):
            sel = idx[:, r] == j
            if not sel.any():
                continue
            for lev in np.unique(q[sel, r]):
                if lev <= 0:
                    continue
                ids = np.nonzero(sel & (q[:, r] == lev))[0].tolist()
                vgs[n].add(ids, float(lev), 'ADD')
    mod = body.modifiers.new('Armature', 'ARMATURE')
    mod.object = rig
    return names


def parent_to_bone(obj, rig, bone):
    bpy.context.view_layer.update()
    mw = obj.matrix_world.copy()
    obj.parent = rig; obj.parent_type = 'BONE'; obj.parent_bone = bone
    bpy.context.view_layer.update()
    obj.matrix_world = mw


# ------------------------------------------------------------------ walk cycle
def walk_amp(t):
    return TL.ramp(t, *TL.WALK_RAMP)


def ground_offset(t, v):
    """integrated slide of the ground (+Y) at speed v * amp(t)"""
    ts = np.linspace(0, t, max(2, int(t * 60)))
    return float(np.trapezoid([walk_amp(a) for a in ts], ts) * v) if t > 0 else 0.0


def foot_offset(phase, stride, lift):
    """phase in [0,1): stance 0..0.62 moves the foot back (+Y), swing returns it forward with a lift"""
    duty = 0.62
    if phase < duty:
        u = phase / duty
        return np.array([0.0, -stride / 2 + stride * u, 0.0]), 0.0
    u = (phase - duty) / (1 - duty)
    s = 0.5 - 0.5 * np.cos(np.pi * u)
    return np.array([0.0, stride / 2 - stride * s, lift * np.sin(np.pi * u)]), np.sin(np.pi * u)


PHASES = {'HL': 0.0, 'FL': 0.25, 'HR': 0.5, 'FR': 0.75}
STRIDE = 0.34
SPEED = STRIDE / (0.62 * TL.WALK_PERIOD)


def animate_walk(rig):
    pb = rig.pose.bones
    f0 = int(TL.t2f(TL.WALK_RAMP[0])) - 2
    for f in range(f0, TL.FRAMES + 1):
        t = TL.f2t(f); A = walk_amp(t)
        ph = (t - TL.WALK_RAMP[0]) / TL.WALK_PERIOD
        for leg, p0 in PHASES.items():
            off, sw = foot_offset((ph + p0) % 1.0, STRIDE, 0.065 if leg[0] == 'F' else 0.055)
            b = pb[('ik_hand_' if leg[0] == 'F' else 'ik_foot_') + leg[1]]
            # pose-space offset: bone local axes differ, so convert the world offset
            M = b.bone.matrix_local.to_3x3().inverted()
            b.location = M @ Vector(off * A)
            b.rotation_mode = 'XYZ'
            b.keyframe_insert('location', frame=f)
        # body bob (two per cycle), slight roll, head sway, tail sway
        bob = 0.010 * A * np.sin(4 * np.pi * ph)
        for n, amp_r in (('hips', 1.0), ('chest', -0.6)):
            b = pb[n]; b.rotation_mode = 'XYZ'
            b.rotation_euler = (0.012 * A * np.sin(4 * np.pi * ph + (0 if n == 'hips' else 1.5)) * amp_r, 0.035 * A * np.sin(2 * np.pi * ph) * amp_r, 0)
            b.keyframe_insert('rotation_euler', frame=f)
        b = pb['root']; b.location = (0, bob * 0.0, 0)   # root stays (paws planted)
        b = pb['hips']; b.location = Vector((0, 0, 0)) + (b.bone.matrix_local.to_3x3().inverted() @ Vector((0, 0, bob)))
        b.keyframe_insert('location', frame=f)
        b = pb['head']; b.rotation_mode = 'XYZ'
        mouth = TL.ramp(t, TL.MOUTH[0], TL.MOUTH[1])
        b.rotation_euler = (0.05 * A * np.sin(4 * np.pi * ph + 0.8) - 0.06 * mouth, 0.0, 0.07 * A * np.sin(2 * np.pi * ph + 0.4))
        b.keyframe_insert('rotation_euler', frame=f)
        b = pb['neck']; b.rotation_mode = 'XYZ'
        b.rotation_euler = (0.03 * A * np.sin(4 * np.pi * ph), 0, 0.04 * A * np.sin(2 * np.pi * ph))
        b.keyframe_insert('rotation_euler', frame=f)
        flick = np.exp(-((t - 25.9) / 0.22) ** 2) + np.exp(-((t - 22.6) / 0.2) ** 2)
        for k, n in enumerate(('tail1', 'tail2', 'tail3')):
            b = pb[n]; b.rotation_mode = 'XYZ'
            b.rotation_euler = (0.15 * flick * (k + 1) * 0.6, 0, A * (0.10 * np.sin(2 * np.pi * ph - 0.7 * k) + 0.5 * flick * np.sin(2 * np.pi * 3.0 * t)))
            b.keyframe_insert('rotation_euler', frame=f)
        b = pb['jaw']; b.rotation_mode = 'XYZ'
        b.rotation_euler = (np.radians(14) * mouth, 0, 0)
        b.keyframe_insert('rotation_euler', frame=f)
    # rest keys before the walk
    for n in ('hips', 'chest', 'head', 'neck', 'tail1', 'tail2', 'tail3', 'jaw'):
        pb[n].rotation_euler = (0, 0, 0); pb[n].keyframe_insert('rotation_euler', frame=1)
    for n in ('ik_hand_L', 'ik_hand_R', 'ik_foot_L', 'ik_foot_R', 'hips'):
        pb[n].location = (0, 0, 0); pb[n].keyframe_insert('location', frame=1)
