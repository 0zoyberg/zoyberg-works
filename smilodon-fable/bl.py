"""Blender-side helpers: meshes from numpy, image io, small utilities."""
import bpy, numpy as np, os


def new_mesh(name, v, q, smooth=True):
    me = bpy.data.meshes.new(name)
    v = np.ascontiguousarray(v, np.float32); q = np.ascontiguousarray(q, np.int32)
    me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel())
    me.loops.add(q.size); me.loops.foreach_set('vertex_index', q.ravel())
    me.polygons.add(len(q)); me.polygons.foreach_set('loop_start', np.arange(0, q.size, q.shape[1], dtype=np.int32))
    try: me.polygons.foreach_set('loop_total', np.full(len(q), q.shape[1], np.int32))
    except Exception: pass
    me.update(calc_edges=True)
    if smooth: me.polygons.foreach_set('use_smooth', np.ones(len(q), bool))
    return me


def new_obj(name, me, coll=None, mat=None):
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if mat is not None and me is not None and hasattr(me, 'materials'): me.materials.append(mat)
    return ob


def get_coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c)
    return c


def load_rgba(path):
    im = bpy.data.images.load(path, check_existing=False); w, h = im.size
    a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1].copy()


def save_png(path, arr):
    if arr.ndim == 2: arr = np.repeat(arr[:, :, None], 3, 2)
    h, w, c = arr.shape
    rgba = np.ones((h, w, 4), np.float32); rgba[:, :, :c] = arr
    im = bpy.data.images.new('tmp_save', w, h, alpha=False)
    im.pixels.foreach_set(np.ascontiguousarray(rgba[::-1]).ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im)


def wipe():
    bpy.ops.wm.read_factory_settings(use_empty=True)
