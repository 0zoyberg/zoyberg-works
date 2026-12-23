"""Poses the tower, bells, hook and cable from bone slopes; can key every frame."""
import bpy, math
import numpy as np
from mathutils import Matrix, Quaternion, Vector
import motion, crane

O = lambda n: bpy.data.objects[n]


def pose(sl, key=None):
    rig = O('spine')
    prev = 0.0
    for i, pb in enumerate(rig.pose.bones):
        q = Quaternion((0, 1, 0), float(sl[i]) - prev)
        prev = float(sl[i])
        R = pb.bone.matrix_local.to_quaternion()
        pb.rotation_quaternion = R.inverted() @ q @ R
        if key is not None:
            pb.keyframe_insert('rotation_quaternion', frame=key)


def ride(ob, sl, swing=0.0, key=None):
    """Put a bell or its beam on the bent tower; swing = extra rotation about Y."""
    p = motion.deform(np.array(ob['hang']), sl)
    a = motion.slope_at(ob['hang'][2], sl)
    ob.matrix_world = Matrix.Translation(Vector(p)) @ Matrix.Rotation(a + swing, 4, 'Y') @ Matrix.Rotation(ob['theta'], 4, 'Z')
    if key is not None:
        ob.keyframe_insert('location', frame=key); ob.keyframe_insert('rotation_euler', frame=key)


def ring_point(sl):
    return motion.deform(np.array(O('spine')['ring_pt']), sl)


def hang_hook(p, tip, sag=0.0, key=None):
    """Hook bearing point at p, cable straight to the boom tip."""
    p, tip = Vector([float(x) for x in p]), Vector([float(x) for x in tip])
    d = tip - p
    L = d.length
    a = math.atan2(d.x, d.z)
    h, c = O('hook'), O('cable')
    h.location, h.rotation_euler = p, (0, a, 0)
    q = p + d / L * (crane.BLOCK_TOP - .05)
    c.location, c.rotation_euler, c.scale = q, (0, a, 0), (1, 1, L - crane.BLOCK_TOP + .05)
    c.data.shape_keys.key_blocks['sag'].value = sag
    if key is not None:
        for o, chans in ((h, ('location', 'rotation_euler')), (c, ('location', 'rotation_euler', 'scale'))):
            for ch in chans:
                o.keyframe_insert(ch, frame=key)
        c.data.shape_keys.key_blocks['sag'].keyframe_insert('value', frame=key)


def still_pose(sl):
    pose(sl)
    for i in range(7):
        ride(O(f'bell{i}'), sl); ride(O(f'beam{i}'), sl)
    hang_hook(ring_point(sl), crane.TIP)


def hook_at(t, s0, s1):
    """Free swing below the boom tip after T0, formula from the brief."""
    T = crane.TIP
    def pol(p):
        return math.hypot(p[0] - T[0], T[2] - p[2]), math.atan2(p[0] - T[0], T[2] - p[2])
    (L0, A0), (L1, A1) = pol(ring_point(s0)), pol(ring_point(s1))
    m, c = motion.swing_mix(t)
    L, A = L0 + (L1 - L0) * m, (A0 + (A1 - A0) * m) * c
    return np.array([T[0] + L * math.sin(A), 0.0, T[2] - L * math.cos(A)])
