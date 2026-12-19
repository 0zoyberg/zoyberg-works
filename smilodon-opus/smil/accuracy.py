# accuracy.py - silhouette IoU against the four reference masks.
# Method (identical for every pass and view): orthographic EEVEE render of the cat only,
# both masks cropped to their bounding boxes, scaled uniformly to the same width,
# box centres aligned, IoU computed; accuracy = mean over the four views.
import os
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEWS = ('front', 'left', 'back', 'right')
# camera direction (from the cat to the camera)
VIEW_DIR = {'front': (0, -1, 0), 'left': (1, 0, 0), 'back': (0, 1, 0), 'right': (-1, 0, 0)}
CMP_W = 480


def _load_png(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1]


def ref_mask(view):
    if not hasattr(ref_mask, 'cache'):
        ref_mask.cache = {}
    if view not in ref_mask.cache:
        ref_mask.cache[view] = _load_png(os.path.join(HERE, f'ref_mask_{view}.png'))[..., 0] > 0.5
    return ref_mask.cache[view]


def _crop(m):
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _to_width(m, w):
    h0, w0 = m.shape
    h = max(1, int(round(h0 * w / w0)))
    # area-average resample (supersample by nearest from a 2x grid)
    yi = np.clip(((np.arange(h * 2) + 0.5) * h0 / (h * 2)).astype(int), 0, h0 - 1)
    xi = np.clip(((np.arange(w * 2) + 0.5) * w0 / (w * 2)).astype(int), 0, w0 - 1)
    s = m[yi][:, xi].astype(np.float32)
    s = s.reshape(h, 2, w, 2).mean(axis=(1, 3))
    return s >= 0.5


def iou(model, ref, w=CMP_W):
    a = _to_width(_crop(model), w); b = _to_width(_crop(ref), w)
    H = max(a.shape[0], b.shape[0]) + 4
    A = np.zeros((H, w), bool); B = np.zeros((H, w), bool)
    oa = (H - a.shape[0]) // 2; ob = (H - b.shape[0]) // 2
    A[oa:oa + a.shape[0]] = a; B[ob:ob + b.shape[0]] = b
    inter = (A & B).sum(); uni = (A | B).sum()
    return inter / max(uni, 1), A, B


class SilhouetteRenderer:
    """renders silhouettes of a set of objects in a private scene"""

    def __init__(self, res=720):
        sc = bpy.data.scenes.get('SIL') or bpy.data.scenes.new('SIL')
        self.sc = sc
        sc.render.engine = 'BLENDER_EEVEE'
        sc.render.resolution_x = res; sc.render.resolution_y = res
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = 'PNG'
        sc.render.image_settings.color_mode = 'RGBA'
        sc.eevee.taa_render_samples = 1
        sc.render.filter_size = 0.01
        if sc.world is None:
            sc.world = bpy.data.worlds.new('SILW')
        cam = bpy.data.objects.get('SIL_CAM')
        if cam is None:
            cd = bpy.data.cameras.new('SIL_CAM'); cd.type = 'ORTHO'
            cam = bpy.data.objects.new('SIL_CAM', cd); sc.collection.objects.link(cam)
        sc.camera = cam; self.cam = cam
        mat = bpy.data.materials.get('SIL_MAT')
        if mat is None:
            mat = bpy.data.materials.new('SIL_MAT'); mat.use_nodes = True
            nt = mat.node_tree; nt.nodes.clear()
            e = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial')
            nt.links.new(e.outputs[0], o.inputs[0])
        sc.view_layers[0].material_override = mat
        self.coll = bpy.data.collections.get('SIL_OBJS') or bpy.data.collections.new('SIL_OBJS')
        if self.coll.name not in sc.collection.children:
            sc.collection.children.link(self.coll)
        self.tmp = os.path.join(HERE, 'dev', '_sil.png')
        os.makedirs(os.path.dirname(self.tmp), exist_ok=True)

    def set_objects(self, objs):
        for o in list(self.coll.objects):
            self.coll.objects.unlink(o)
        for o in objs:
            self.coll.objects.link(o)
        self.objs = objs

    def render(self, view, frame=1):
        sc = self.sc
        sc.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        # bounds of evaluated objects
        lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
        for o in self.objs:
            if o.type not in ('MESH', 'CURVE', 'META', 'SURFACE'):
                continue
            ev = o.evaluated_get(dg)
            for c in ev.bound_box:
                w = ev.matrix_world @ Vector(c)
                lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
        ctr = (lo + hi) / 2; ext = (hi - lo)
        d = Vector(VIEW_DIR[view])
        self.cam.data.ortho_scale = max(ext) * 1.12
        self.cam.location = ctr + d * 6.0
        self.cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        self.cam.data.clip_end = 20
        sc.render.filepath = self.tmp
        bpy.ops.render.render(write_still=True, scene=sc.name)
        a = _load_png(self.tmp)[..., 3]
        return a > 0.5


def measure(renderer, objs, frame=1, overlay_path=None, label=''):
    renderer.set_objects(objs)
    res = {}; tiles = []
    for v in VIEWS:
        m = renderer.render(v, frame)
        if not m.any():
            res[v] = 0.0; tiles.append(None); continue
        s, A, B = iou(m, ref_mask(v))
        res[v] = float(s)
        tiles.append((A, B, s))
    res['mean'] = float(np.mean([res[v] for v in VIEWS]))
    if overlay_path:
        save_overlay(overlay_path, tiles, res, label)
    return res


# --- tiny bitmap font for the overlay labels
_FONT = {
    '0': '01110100011001110101110011000101110', '1': '00100011000010000100001000010001110',
    '2': '01110100010000100010001000100011111', '3': '11110000010000101110000010000111110',
    '4': '00010001100101010010111110001000010', '5': '11111100001111000001000011000101110',
    '6': '00110010001000011110100011000101110', '7': '11111000010001000100010000100001000',
    '8': '01110100011000101110100011000101110', '9': '01110100011000101111000010001001100',
    '.': '00000000000000000000000000110001100', '%': '11000110010001000100010000100110011',
    ' ': '0' * 35,
}
for ch, s in {'F': '11111100001000011110100001000010000', 'R': '11110100011000111110101001001010001',
              'O': '01110100011000110001100011000101110', 'N': '10001110011010110011100011000110001',
              'T': '11111001000010000100001000010000100', 'L': '10000100001000010000100001000011111',
              'E': '11111100001000011110100001000011111', 'B': '11110100011000111110100011000111110',
              'A': '01110100011000111111100011000110001', 'C': '01110100011000010000100001000101110',
              'K': '10001100101010011000101001001010001', 'I': '01110001000010000100001000010001110',
              'G': '01110100011000010111100011000101111', 'H': '10001100011000111111100011000110001',
              'M': '10001110111010110101100011000110001', 'U': '10001100011000110001100011000101110',
              'S': '01111100001000001110000010000111110', 'P': '11110100011000111110100001000010000',
              'D': '11110100011000110001100011000111110', 'Y': '10001100010101000100001000010000100',
              ':': '00000011000110000000011000110000000', '_': '00000000000000000000000000000011111',
              '-': '00000000000000011111000000000000000', 'X': '10001100010101000100010101000110001',
              'W': '10001100011000110101101011101110001', 'V': '10001100011000110001100010101000100'}.items():
    _FONT[ch] = s


def draw_text(img, text, x, y, scale=3, color=(1, 1, 1)):
    for i, ch in enumerate(text.upper()):
        g = _FONT.get(ch, _FONT[' '])
        for r in range(7):
            for c in range(5):
                if g[r * 5 + c] == '1':
                    y0 = y + r * scale; x0 = x + (i * 6 + c) * scale
                    img[y0:y0 + scale, x0:x0 + scale] = color


def save_overlay(path, tiles, res, label):
    T = 520
    canvas = np.full((T * 2 + 60, T * 2, 3), 0.08, np.float32)
    for k, (v, t) in enumerate(zip(VIEWS, tiles)):
        r, c = divmod(k, 2)
        tile = np.full((T, T, 3), 0.12, np.float32)
        if t is not None:
            A, B, s = t
            h, w = A.shape
            sc_ = min((T - 60) / h, (T - 20) / w)
            hh, ww = int(h * sc_), int(w * sc_)
            yi = np.clip((np.arange(hh) / sc_).astype(int), 0, h - 1); xi = np.clip((np.arange(ww) / sc_).astype(int), 0, w - 1)
            a = A[yi][:, xi]; b = B[yi][:, xi]
            img = np.full((hh, ww, 3), 0.12, np.float32)
            img[b & ~a] = (0.85, 0.25, 0.20)     # reference only  (red)
            img[a & ~b] = (0.20, 0.55, 0.95)     # model only      (blue)
            img[a & b] = (0.90, 0.86, 0.78)      # overlap         (ivory)
            oy = 50 + (T - 60 - hh) // 2; ox = (T - ww) // 2
            tile[oy:oy + hh, ox:ox + ww] = img
        draw_text(tile, f"{v} {res[v] * 100:.1f}%", 14, 14, 3)
        canvas[60 + r * T:60 + (r + 1) * T, c * T:(c + 1) * T] = tile
    draw_text(canvas, f"{label} ACCURACY {res['mean'] * 100:.1f}%", 14, 16, 4, (1, 0.85, 0.5))
    h, w, _ = canvas.shape
    img = bpy.data.images.new('ovl_save', w, h, alpha=False)
    rgba = np.dstack([canvas, np.ones((h, w))])[::-1].astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path; img.file_format = 'PNG'; img.save()
    bpy.data.images.remove(img)
