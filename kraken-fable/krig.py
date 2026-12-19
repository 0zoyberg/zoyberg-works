# krig.py — armature: 8 x 24-bone FK chains + root, body, mantle, mantle_tip, eyes, lids. Called from kassemble.py
import bpy, os, math
import numpy as np
from mathutils import Vector, Matrix
from kspec import *

def at(C, ell, l):
    return Vector([float(np.interp(l, ell, C[:, a])) for a in range(3)])

def build_rig(variant="std"):
    D = np.load(os.path.join(W, "kraken_data_%s.npz" % variant))
    scn = bpy.context.scene
    arm = bpy.data.armatures.new("KrakenRig"); ao = bpy.data.objects.new("rig", arm); scn.collection.objects.link(ao)
    for o in scn.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = ao; ao.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); E = arm.edit_bones
    def bone(name, head, tail, parent=None, connect=False, zdir=None):
        b = E.new(name); b.head = Vector(head); b.tail = Vector(tail)
        if parent is not None: b.parent = E[parent]; b.use_connect = connect
        if zdir is not None: b.align_roll(Vector(zdir))
        return b
    bone("root", (0, 0, 0), (0, 0, 0.30))
    bone("body", CROWN, (0, 0, 1.45), "root", zdir=(0, -1, 0))
    bone("mantle", (0, 0.03, 1.45), (0, 0.13, 1.74), "body", zdir=(0, -1, 0))
    bone("mantle_tip", (0, 0.13, 1.74), (0, 0.21, 2.02), "mantle", True, zdir=(0, -1, 0))
    for i, tag in enumerate(("R", "L")):
        c, d, xr, yr = (Vector(D[k][i]) for k in ("eye_c", "eye_d", "eye_xr", "eye_yr"))
        bone("eye_" + tag, c, c + d * 0.10, "body", zdir=(0, 0, 1))
        bone("lid_up_" + tag, c, c + d * 0.09, "body", zdir=-yr)
        bone("lid_lo_" + tag, c, c + d * 0.08, "body", zdir=-yr)
    nb = N_BONES_MAIN + N_BONES_SPIRAL
    for t in range(8):
        C, N, ell, J = D["C%d" % t], D["N%d" % t], D["ell%d" % t], D["J%d" % t]
        for j in range(nb):
            n = at(N, ell, 0.5 * (J[j] + J[j + 1]))
            bone("T%d_%02d" % (t, j), at(C, ell, J[j]), at(C, ell, J[j + 1]), "body" if j == 0 else "T%d_%02d" % (t, j - 1), j > 0, zdir=n)
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ao.pose.bones: pb.rotation_mode = 'XYZ'

    # visible bones (octahedra) for the process stage
    V = []; F = []; grp = []
    for b in arm.bones:
        if b.name == "root": continue
        M = b.matrix_local; h = b.head_local; tl = b.tail_local; x = M.col[0].xyz; z = M.col[2].xyz
        w = max(0.006, min(0.035, b.length * 0.16)); m = h + (tl - h) * 0.18; o = len(V)
        V += [h, m + x * w, m + z * w, m - x * w, m - z * w, tl]
        F += [(o, o + 1, o + 2), (o, o + 2, o + 3), (o, o + 3, o + 4), (o, o + 4, o + 1), (o + 5, o + 2, o + 1), (o + 5, o + 3, o + 2), (o + 5, o + 4, o + 3), (o + 5, o + 1, o + 4)]
        grp.append((b.name, list(range(o, o + 6))))
    me = bpy.data.meshes.new("bones_viz"); me.from_pydata([tuple(v) for v in V], [], F); me.update()
    bv = bpy.data.objects.new("bones_viz", me); scn.collection.objects.link(bv)
    for name, ids in grp: bv.vertex_groups.new(name=name).add(ids, 1.0, 'REPLACE')
    bv.hide_render = True

    for name in ("skin", "suckers", "bones_viz", "mucus"):
        if name not in bpy.data.objects: continue
        o = bpy.data.objects[name]; md = o.modifiers.new("arm", 'ARMATURE'); md.object = ao; o.parent = ao
    for tag in ("R", "L"):
        for obn, bn in (("eye_", "eye_"), ("cornea_", "eye_"), ("lid_up_", "lid_up_"), ("lid_lo_", "lid_lo_")):
            o = bpy.data.objects[obn + tag]; b = arm.bones[bn + tag]; mw = o.matrix_world.copy()
            o.parent = ao; o.parent_type = 'BONE'; o.parent_bone = b.name
            o.matrix_parent_inverse = (ao.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
            o.matrix_world = mw
    print("RIG bones:", len(arm.bones))
    return ao
